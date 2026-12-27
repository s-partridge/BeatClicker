"""
Drawable for a set of hexes filled with colors or textures.

Classes:
    HexGridDrawComponent: DrawComponent that fills and outlines hexes
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from itertools import groupby
from operator import itemgetter
from typing import Callable, Container, Iterable, Iterator, Sequence, TypeVar

import pygame
import pygame.gfxdraw

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.hex.strip import HexStrip, build_hex_strips
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.repeating_texture import RepeatingTexture

# An RGB color with components from 0 to 255
Color = tuple[int, int, int]

# What a hex is filled with
Paint = Color | RepeatingTexture

# An (x, y) point in local space or on screen
Point = tuple[float, float]

# Picks the points of one polygon or line out of the grid's list of points
_PointPicker = Callable[[Sequence[Point]], tuple[Point, ...]]

_Item = TypeVar("_Item")

# Most hexes in one chunk. Longer chunks take fewer calls to draw a whole grid.
# Shorter ones waste less when only a small area is drawn.
MAX_CHUNK_LENGTH = 16

# Decimal places, in hex sizes, to which corners must match to be the same point
_CORNER_PRECISION = 6


@dataclass(frozen=True, slots=True)
class _Piece:
    """
    A part of the grid that can be skipped when it is out of view.

    :ivar minimum: Smallest x and y of any point, in local space
    :vartype minimum: Vec2
    :ivar maximum: Largest x and y of any point, in local space
    :vartype maximum: Vec2
    """

    minimum: Vec2
    maximum: Vec2


@dataclass(frozen=True, slots=True)
class _BaseFill(_Piece):
    """
    An unbroken line of filled hexes, filled with the grid's most common paint.

    :ivar polygon: The whole shape
    :vartype polygon: _PointPicker
    :ivar core: Opposite corners of the rectangle between the outermost tips of
                the line, or None if part of that rectangle must not be filled
    :vartype core: _PointPicker or None
    :ivar ends: The shapes left over at either end of the core
    :vartype ends: tuple[_PointPicker, _PointPicker]
    """

    polygon: _PointPicker
    core: _PointPicker | None
    ends: tuple[_PointPicker, _PointPicker]


@dataclass(frozen=True, slots=True)
class _Chunk(_Piece):
    """
    Everything drawn over the base fills for a few neighboring hexes in a line.

    :ivar fills: Polygons in paints other than the most common one
    :vartype fills: list[tuple[Paint, _PointPicker]]
    :ivar outlines: Lines along the edges of the hexes
    :vartype outlines: list[_PointPicker]
    """

    fills: list[tuple[Paint, _PointPicker]]
    outlines: list[_PointPicker]


_PieceType = TypeVar("_PieceType", bound=_Piece)


class HexGridDrawComponent(DrawComponent):
    """
    DrawComponent that fills and outlines a set of hexes.

    Each hex has its own paint, which is a color or a RepeatingTexture, or None
    to draw only its outline. A texture continues from hex to hex, wherever the
    same RepeatingTexture is used. The layout places the hexes in the owner's
    local space, and the owner's transform places them in the world.

    Performance
    ===========

    A large grid that rarely changes should be static (see DrawComponent), so
    that it is not redrawn every frame.

    Hexes are drawn in chunks, which are short strips of neighbors (see
    HexStrip). Chunks outside the area being drawn are skipped. Corners shared
    between hexes are stored and transformed once, and unless the view is
    rotated, so are the coordinates shared between corners.

    The time to fill a polygon depends on its number of points times its
    height, so fills avoid the zigzag sides of strips where they can. The most
    common paint is drawn first, under every filled hex. Those fills are free
    to cover parts of neighboring hexes, because the neighbors either have the
    same paint or are drawn afterward, so their sides can be straight. Unless
    the view is rotated, they are mostly rectangles, which pygame fills several
    times faster than polygons. Other paints are drawn over them with exact
    shapes. A grid mostly of one paint is therefore cheap, and one with a
    different color in every hex costs about one polygon per hex.

    Each texture in view is first drawn over a layer the size of the area being
    drawn, and hexes are filled from the layer. The cost of a layer does not
    depend on how many hexes use it, so this suits a few textures that each
    cover many hexes.

    Each chunk outlines its first side and the edges between its hexes. Its
    second side is outlined by the chunks next to it, except where there are no
    hexes.

    Chunks are built when the hexes are given, at creation or by set_tiles(),
    which takes much longer than drawing them. To change a few hexes of a large
    grid often, draw them with a second, smaller grid on a higher layer.

    Instance Variables
    ==================

    :ivar _outline_color: Color of hex outlines, or None for no outlines
    :vartype _outline_color: tuple[int, int, int] or None
    :ivar _outline_width: Width of hex outlines in pixels
    :vartype _outline_width: int
    :ivar _outline_opacity: How much outlines hide what is under them, from 0 to 1
    :vartype _outline_opacity: float
    :ivar _outline_layer: Where translucent outlines are drawn before being
                          blended, or None before they are first drawn
    :vartype _outline_layer: pygame.Surface or None
    :ivar _layout: Places hexes in the owner's local space
    :vartype _layout: HexLayout
    :ivar _base_paint: The most common paint, or None if nothing is filled
    :vartype _base_paint: Paint or None
    :ivar _corners: Every hex corner in local space
    :vartype _corners: _CornerTable
    :ivar _base_fills: Fills in the most common paint, drawn first
    :vartype _base_fills: list[_BaseFill]
    :ivar _chunks: Every chunk of hexes
    :vartype _chunks: list[_Chunk]
    :ivar _texture_layers: Each texture drawn so far, laid out for the last
                           view it was drawn in
    :vartype _texture_layers: dict[RepeatingTexture, pygame.Surface]
    """

    def __init__(self, transform: TransformComponent, layout: HexLayout,
                 tiles: Iterable[tuple[HexCoord, Paint | None]],
                 outline_color: Color | None = None, outline_width: int = 1,
                 outline_opacity: float = 1.0, layer: int = 0, is_static: bool = False) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param layout: Places hexes in the owner's local space
        :type layout: HexLayout
        :param tiles: Each hex to draw, with its paint, or None to draw only its
                      outline. If a hex is repeated, the last is used.
        :type tiles: Iterable[tuple[HexCoord, Paint or None]]
        :param outline_color: Color of hex outlines, or None for no outlines.
                              Defaults to None.
        :type outline_color: tuple[int, int, int] or None
        :param outline_width: Width of hex outlines in pixels. Defaults to 1.
        :type outline_width: int
        :param outline_opacity: How much outlines hide what is under them, from
                                0 for not at all to 1 for completely. Anything
                                less than 1 is slower to draw. Defaults to 1.
        :type outline_opacity: float
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        :param is_static: Whether the grid rarely changes. Defaults to False.
        :type is_static: bool
        :raises ValueError: If outline_opacity is not between 0 and 1
        """
        super().__init__(transform, layer, is_static)
        if not 0.0 <= outline_opacity <= 1.0:
            raise ValueError(f"Outline opacity must be from 0 to 1, got {outline_opacity}")
        self._outline_color: Color | None = outline_color
        self._outline_width: int = outline_width
        self._outline_opacity: float = outline_opacity
        self._outline_layer: pygame.Surface | None = None
        self._layout: HexLayout = layout
        self._base_paint: Paint | None = None
        self._corners: _CornerTable = _CornerTable(layout.size)
        self._base_fills: list[_BaseFill] = []
        self._chunks: list[_Chunk] = []
        self._texture_layers: dict[RepeatingTexture, pygame.Surface] = {}
        self.set_tiles(tiles)

    def set_tiles(self, tiles: Iterable[tuple[HexCoord, Paint | None]]) -> None:
        """
        Replace the hexes drawn.

        :param tiles: Each hex to draw, with its paint, or None to draw only its
                      outline. If a hex is repeated, the last is used.
        :type tiles: Iterable[tuple[HexCoord, Paint or None]]
        """
        paints = dict(tiles)
        filled = {coord: paint for coord, paint in paints.items() if paint is not None}
        most_common = Counter(filled.values()).most_common(1)
        self._base_paint = most_common[0][0] if most_common else None

        # Everything drawn refers to corners by index, so that hexes can share
        # them. Base fills take few calls whatever their length, so they are
        # not split into chunks.
        self._corners = _CornerTable(self._layout.size)
        self._base_fills = [self._build_base_fill(strip, filled)
                            for strip in build_hex_strips(self._layout, filled)]
        self._chunks = [self._build_chunk(strip, paints)
                        for strip in build_hex_strips(self._layout, paints, MAX_CHUNK_LENGTH)]
        self._texture_layers.clear()
        self._mark_changed()

    def get_local_bounds(self) -> tuple[Vec2, Vec2]:
        """
        Get the smallest axis-aligned rectangle containing every hex.

        :returns: (minimum, maximum) corners in the owner's local space
        :rtype: tuple[Vec2, Vec2]
        :raises ValueError: If there are no hexes
        """
        if not self._chunks:
            raise ValueError("Cannot get the bounds of an empty hex grid")

        minimum = Vec2(min(chunk.minimum.x for chunk in self._chunks),
                       min(chunk.minimum.y for chunk in self._chunks))
        maximum = Vec2(max(chunk.maximum.x for chunk in self._chunks),
                       max(chunk.maximum.y for chunk in self._chunks))
        return minimum, maximum

    def get_clip_margin(self, world_to_screen: Affine2D) -> int:
        """
        Get how far inside the clip area outlines can be inexact.

        :param world_to_screen: The active camera's world-to-screen transform
        :type world_to_screen: Affine2D
        :returns: The length of the longest hex edge plus the outline width,
                  in pixels
        :rtype: int
        """
        if self._outline_color is None:
            return 0
        local_to_screen = world_to_screen @ self._transform.local_to_world
        corners = self._layout.get_corners(HexCoord(0, 0))
        # Opposite edges of a hex are the same length
        longest = max(local_to_screen.transform_vector(end - start).get_length()
                      for start, end in zip(corners[:3], corners[1:4]))
        return math.ceil(longest) + self._outline_width + 1

    def _build_base_fill(self, strip: HexStrip, filled: Container[HexCoord]) -> _BaseFill:
        """
        Prepare the fill under a strip of filled hexes.

        :param strip: The strip
        :type strip: HexStrip
        :param filled: The hexes that have a paint
        :type filled: Container[HexCoord]
        :returns: The fill
        :rtype: _BaseFill
        """
        first_side = self._corners.get_indices(strip.first_side)
        second_side = self._corners.get_indices(strip.second_side)
        first = [first_side[position]
                 for position in _get_straightened_positions(strip.first_neighbors, filled)]
        second = [second_side[position]
                  for position in _get_straightened_positions(strip.second_neighbors, filled)]

        # The outermost tips are the second point from each end. A side with
        # nothing but its ends and those tips is straight between them. If
        # either side has more, the rectangle between the tips would cover part
        # of a hex that is not filled.
        is_straight = max(len(first), len(second)) <= 4
        core = itemgetter(first_side[1], second_side[-2]) if is_straight else None
        ends = (itemgetter(first_side[0], first_side[1], second_side[1], second_side[0]),
                itemgetter(first_side[-2], first_side[-1], second_side[-1], second_side[-2]))
        return _BaseFill(strip.minimum, strip.maximum,
                         itemgetter(*first, *second[::-1]), core, ends)

    def _build_chunk(self, strip: HexStrip, paints: dict[HexCoord, Paint | None]) -> _Chunk:
        """
        Prepare everything drawn over the base fills for a strip of hexes.

        :param strip: The strip
        :type strip: HexStrip
        :param paints: Every hex in the grid, with its paint or None
        :type paints: dict[HexCoord, Paint or None]
        :returns: The chunk
        :rtype: _Chunk
        """
        first_side = self._corners.get_indices(strip.first_side)
        second_side = self._corners.get_indices(strip.second_side)

        fills = []
        for paint, start, end in _get_runs(strip.coords, paints.get):
            if paint is not None and paint != self._base_paint:
                positions = slice(2 * start, 2 * end + 1)
                fills.append((paint, itemgetter(*first_side[positions],
                                                *second_side[positions][::-1])))

        outlines = [itemgetter(*_get_comb(first_side, second_side))]
        for is_covered, start, end in _get_runs(strip.second_neighbors, paints.__contains__):
            if not is_covered:
                # Edge i joins points i and i + 1, so a run of edges has one
                # more point than it has edges
                outlines.append(itemgetter(*second_side[start:end + 1]))

        return _Chunk(strip.minimum, strip.maximum, fills, outlines)

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Fill every hex in the surface's clip area, then outline them.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        # A transform that collapses the grid onto a line leaves nothing to see
        if local_to_screen.get_determinant() == 0.0:
            return
        chunks = self._get_visible(self._chunks, surface.get_clip(), local_to_screen)
        if not chunks:
            return
        points = self._corners.get_pixels(local_to_screen)

        paints = {paint for chunk in chunks for paint, _ in chunk.fills}
        paints.add(self._base_paint)
        for paint in paints:
            if isinstance(paint, RepeatingTexture):
                self._lay_out_texture(paint, surface, local_to_screen)

        # Base fills can cover parts of hexes in other lines, so all of them
        # are drawn before anything else
        for fill in self._get_visible(self._base_fills, surface.get_clip(), local_to_screen):
            self._draw_base_fill(surface, fill, points, local_to_screen.is_axis_aligned)
        for chunk in chunks:
            for paint, pick_points in chunk.fills:
                self._draw_polygon(surface, paint, pick_points(points))

        if self._outline_color is None:
            return
        if self._outline_opacity >= 1.0:
            self._draw_outlines(surface, self._outline_color, chunks, points)
            return

        # pygame's lines replace pixels instead of blending with them, so
        # translucent ones are drawn on a transparent layer, which is then
        # blended with the surface. This also keeps the opacity even where
        # lines overlap.
        clip = surface.get_clip()
        if self._outline_layer is None or self._outline_layer.get_size() != surface.get_size():
            self._outline_layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA, 32)
        self._outline_layer.set_clip(clip)
        self._outline_layer.fill((0, 0, 0, 0))
        color = (*self._outline_color, round(255 * self._outline_opacity))
        self._draw_outlines(self._outline_layer, color, chunks, points)
        surface.blit(self._outline_layer, clip, clip)

    def _draw_outlines(self, surface: pygame.Surface, color: tuple[int, ...],
                       chunks: list[_Chunk], points: list[Point]) -> None:
        """
        Draw the outlines of every hex in some chunks.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param color: The color, with alpha if the surface has it
        :type color: tuple[int, ...]
        :param chunks: The chunks
        :type chunks: list[_Chunk]
        :param points: The grid's points in screen pixels
        :type points: list[tuple[float, float]]
        """
        for chunk in chunks:
            for pick_points in chunk.outlines:
                pygame.draw.lines(surface, color, False, pick_points(points), self._outline_width)

    def _draw_base_fill(self, surface: pygame.Surface, fill: _BaseFill, points: list[Point],
                        is_axis_aligned: bool) -> None:
        """
        Fill a line of hexes with the most common paint.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param fill: The fill
        :type fill: _BaseFill
        :param points: The grid's points in screen pixels
        :type points: list[tuple[float, float]]
        :param is_axis_aligned: Whether the grid's axes line up with the screen's
        :type is_axis_aligned: bool
        """
        if fill.core is None or not is_axis_aligned:
            self._draw_polygon(surface, self._base_paint, fill.polygon(points))
            return

        (x1, y1), (x2, y2) = fill.core(points)
        # Polygons include the pixels their edges are on, so the rectangle does
        # too. It is clipped here because fill() draws a rectangle that starts
        # off the surface at the wrong size.
        core = pygame.Rect(min(x1, x2), min(y1, y2), abs(x2 - x1) + 1, abs(y2 - y1) + 1)
        core = core.clip(surface.get_clip())
        if isinstance(self._base_paint, RepeatingTexture):
            surface.blit(self._texture_layers[self._base_paint], core, core)
        else:
            surface.fill(self._base_paint, core)
        for pick_points in fill.ends:
            self._draw_polygon(surface, self._base_paint, pick_points(points))

    def _draw_polygon(self, surface: pygame.Surface, paint: Paint,
                      points: Sequence[Point]) -> None:
        """
        Fill a polygon. A texture must already be laid out for the view.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param paint: What to fill it with
        :type paint: Paint
        :param points: The polygon's corners in screen pixels
        :type points: Sequence[tuple[float, float]]
        """
        if not isinstance(paint, RepeatingTexture):
            pygame.draw.polygon(surface, paint, points)
            return

        # textured_polygon() raises an error if no part of the polygon is in
        # the clip area
        clip = surface.get_clip()
        xs, ys = zip(*points)
        if (max(xs) < clip.left or min(xs) >= clip.right
                or max(ys) < clip.top or min(ys) >= clip.bottom):
            return
        # The layer lines up with the surface, so it needs no offset
        pygame.gfxdraw.textured_polygon(surface, points, self._texture_layers[paint], 0, 0)

    def _lay_out_texture(self, texture: RepeatingTexture, surface: pygame.Surface,
                         local_to_screen: Affine2D) -> None:
        """
        Draw a texture over its layer, ready to fill hexes from.

        :param texture: The texture
        :type texture: RepeatingTexture
        :param surface: The surface the hexes will be drawn onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        layer = self._texture_layers.get(texture)
        if layer is None or layer.get_size() != surface.get_size():
            layer = pygame.Surface(surface.get_size(), 0, surface)
            self._texture_layers[texture] = layer
        layer.set_clip(surface.get_clip())
        texture.cover(layer, local_to_screen)

    def _get_visible(self, pieces: list[_PieceType], area: pygame.Rect,
                     local_to_screen: Affine2D) -> list[_PieceType]:
        """
        Find the pieces of the grid that may be visible in an area of the screen.

        :param pieces: The pieces
        :type pieces: list[_PieceType]
        :param area: The area, in pixels
        :type area: pygame.Rect
        :param local_to_screen: Transform from local space to screen pixels.
                                Must have an inverse.
        :type local_to_screen: Affine2D
        :returns: The pieces that reach the area
        :rtype: list[_PieceType]
        """
        # Comparing in local space takes one transform for the area instead of
        # one for each piece. Outlines and rounding extend past the hexes.
        margin = self._outline_width + 1
        low, high = local_to_screen.inverse().transform_bounds(
            Vec2(area.left - margin, area.top - margin),
            Vec2(area.right + margin, area.bottom + margin))
        return [piece for piece in pieces
                if piece.maximum.x >= low.x and piece.minimum.x <= high.x
                and piece.maximum.y >= low.y and piece.minimum.y <= high.y]


class _CornerTable:
    """
    Every distinct hex corner in a grid, each with an index.

    The corners of a grid line up in columns and rows, so a grid has far fewer
    distinct x and y values than corners. The table stores each value once, and
    each corner as a pair of indices.

    Neighboring hexes compute their shared corners from different centers, so
    the results can differ by a rounding error. Values are matched after
    rounding.

    :ivar _hex_size: Size of the hexes, which sets the rounding
    :vartype _hex_size: Vec2
    :ivar _xs: The distinct x values
    :vartype _xs: list[float]
    :ivar _ys: The distinct y values
    :vartype _ys: list[float]
    :ivar _corner_xs: Index of each corner's x value
    :vartype _corner_xs: list[int]
    :ivar _corner_ys: Index of each corner's y value
    :vartype _corner_ys: list[int]
    :ivar _x_indices: Index of each x value, by its rounded value
    :vartype _x_indices: dict[float, int]
    :ivar _y_indices: Index of each y value, by its rounded value
    :vartype _y_indices: dict[float, int]
    :ivar _corner_indices: Index of each corner, by the indices of its values
    :vartype _corner_indices: dict[tuple[int, int], int]
    :ivar _last_view: The transform get_pixels() was last given, or None
    :vartype _last_view: Affine2D or None
    :ivar _last_pixels: What it returned
    :vartype _last_pixels: list[tuple[float, float]]
    """

    def __init__(self, hex_size: Vec2) -> None:
        """
        Initialize with no corners.

        :param hex_size: Size of the hexes the corners belong to
        :type hex_size: Vec2
        """
        self._hex_size: Vec2 = hex_size
        self._xs: list[float] = []
        self._ys: list[float] = []
        self._corner_xs: list[int] = []
        self._corner_ys: list[int] = []
        self._x_indices: dict[float, int] = {}
        self._y_indices: dict[float, int] = {}
        self._corner_indices: dict[tuple[int, int], int] = {}
        self._last_view: Affine2D | None = None
        self._last_pixels: list[Point] = []

    def get_indices(self, corners: list[Point]) -> list[int]:
        """
        Get the index of each corner, adding any that are new.

        :param corners: The corners
        :type corners: list[tuple[float, float]]
        :returns: Their indices, in the same order
        :rtype: list[int]
        """
        indices = []
        for x, y in corners:
            x_index = _get_value_index(x, self._hex_size.x, self._xs, self._x_indices)
            y_index = _get_value_index(y, self._hex_size.y, self._ys, self._y_indices)
            new_index = len(self._corner_xs)
            index = self._corner_indices.setdefault((x_index, y_index), new_index)
            if index == new_index:
                self._corner_xs.append(x_index)
                self._corner_ys.append(y_index)
            indices.append(index)
        return indices

    def get_pixels(self, local_to_screen: Affine2D) -> list[Point]:
        """
        Get the screen position of every corner, rounded down to whole pixels.

        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        :returns: The positions, in index order. The caller must not change
                  the list.
        :rtype: list[tuple[float, float]]
        """
        # Drawing one image in several slices asks for the same view repeatedly
        if local_to_screen == self._last_view:
            return self._last_pixels

        if local_to_screen.is_axis_aligned:
            # Each screen coordinate depends only on the matching local one, so
            # only the distinct values need to be transformed
            a, tx = local_to_screen.a, local_to_screen.tx
            d, ty = local_to_screen.d, local_to_screen.ty
            pixels = list(self._combine([(a * x + tx) // 1.0 for x in self._xs],
                                        [(d * y + ty) // 1.0 for y in self._ys]))
        else:
            pixels = local_to_screen.transform_points_to_pixels(self._combine(self._xs, self._ys))
        self._last_view = local_to_screen
        self._last_pixels = pixels
        return pixels

    def _combine(self, xs: list[float], ys: list[float]) -> Iterator[Point]:
        """
        Pair up x and y values to make each corner.

        :param xs: A value for each distinct x
        :type xs: list[float]
        :param ys: A value for each distinct y
        :type ys: list[float]
        :returns: The corners, in index order
        :rtype: Iterator[tuple[float, float]]
        """
        return zip(map(xs.__getitem__, self._corner_xs), map(ys.__getitem__, self._corner_ys))


def _get_value_index(value: float, hex_size: float, values: list[float],
                     indices: dict[float, int]) -> int:
    """
    Get the index of a coordinate value, adding it if it is new.

    :param value: The value
    :type value: float
    :param hex_size: Size of the hexes along the value's axis
    :type hex_size: float
    :param values: The distinct values so far
    :type values: list[float]
    :param indices: Index of each value, by its rounded value
    :type indices: dict[float, int]
    :returns: The value's index
    :rtype: int
    """
    index = indices.setdefault(round(value / hex_size, _CORNER_PRECISION), len(values))
    if index == len(values):
        values.append(value)
    return index


def _get_runs(items: Iterable[HexCoord],
              get_key: Callable[[HexCoord], _Item]) -> list[tuple[_Item, int, int]]:
    """
    Group consecutive hexes that have the same key.

    :param items: The hexes
    :type items: Iterable[HexCoord]
    :param get_key: Returns the key of a hex
    :type get_key: Callable[[HexCoord], _Item]
    :returns: Each run's key, the index of its first hex, and the index after
              its last
    :rtype: list[tuple[_Item, int, int]]
    """
    runs = []
    start = 0
    for key, group in groupby(items, key=get_key):
        end = start + len(list(group))
        runs.append((key, start, end))
        start = end
    return runs


def _get_straightened_positions(neighbors: list[HexCoord],
                                filled: Container[HexCoord]) -> list[int]:
    """
    Get the points needed along one side of a base fill.

    A strip's side zigzags between tips, which point outward, and notches,
    where two hexes meet. The notch between two tips is part of the hex across
    from it. If that hex is filled, the fill can cover the notch, so the notch
    is left out and the side runs straight from tip to tip. Tips along a
    straight stretch are left out too.

    :param neighbors: The hex position across each edge of the side
    :type neighbors: list[HexCoord]
    :param filled: The hexes that have a paint
    :type filled: Container[HexCoord]
    :returns: Positions along the side, in order
    :rtype: list[int]
    """
    # Notches are at even positions, not counting the ends of the side. The
    # edge before a notch belongs to the hex across from it.
    end = len(neighbors)
    kept_notches = [position for position in range(2, end, 2)
                    if neighbors[position - 1] not in filled]
    # Both ends and the tips beside them are always needed
    kept = {0, 1, end - 1, end}
    for notch in kept_notches:
        kept.update((notch - 1, notch, notch + 1))
    return sorted(kept)


def _get_comb(first_side: list[int], second_side: list[int]) -> list[int]:
    """
    Get one path along a strip's first side and every edge across the strip.

    The path is shaped like a comb. At each point where hexes meet, it crosses
    to the second side and back before moving on.

    :param first_side: Indices of the points along the strip's first side
    :type first_side: list[int]
    :param second_side: Indices of the points along the strip's second side
    :type second_side: list[int]
    :returns: Indices of the path's points
    :rtype: list[int]
    """
    # Hexes meet at even positions
    path = []
    for position, index in enumerate(first_side):
        path.append(index)
        if position % 2 == 0:
            path += [second_side[position], index]
    return path
