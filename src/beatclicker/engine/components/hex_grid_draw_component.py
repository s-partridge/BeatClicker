"""
Drawable for a set of colored hexes.

Classes:
    HexGridDrawComponent: DrawComponent that fills and outlines hexes
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import groupby
from typing import Container, Iterable

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.hex.strip import HexStrip, build_hex_strips
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

# An RGB color with components from 0 to 255
Color = tuple[int, int, int]

# Points in local space or on screen, as (x, y) tuples
Points = list[tuple[float, float]]


@dataclass(frozen=True, slots=True)
class _Fill:
    """
    A filled polygon covering neighboring hexes in a strip.

    :ivar color: The fill color
    :vartype color: tuple[int, int, int]
    :ivar first_positions: Positions of the polygon's points on the strip's
                           first side, in order
    :vartype first_positions: list[int]
    :ivar second_positions: Positions of its points on the strip's second
                            side, in reverse order
    :vartype second_positions: list[int]
    """

    color: Color
    first_positions: list[int]
    second_positions: list[int]


@dataclass(frozen=True, slots=True)
class _DrawStrip:
    """
    A strip and everything drawn for it.

    :ivar strip: The strip, in local space
    :vartype strip: HexStrip
    :ivar base_fills: Fills in the grid's most common color, drawn first
    :vartype base_fills: list[_Fill]
    :ivar detail_fills: Fills in every other color, drawn over the base fills
    :vartype detail_fills: list[_Fill]
    :ivar open_edges: Stretches of the second side with no hexes across them
    :vartype open_edges: list[slice]
    """

    strip: HexStrip
    base_fills: list[_Fill]
    detail_fills: list[_Fill]
    open_edges: list[slice]


@dataclass(frozen=True, slots=True)
class _ScreenStrip:
    """
    A strip that is at least partly on screen.

    :ivar first_side: Screen points along the strip's first side
    :vartype first_side: list[tuple[float, float]]
    :ivar second_side: Screen points along the strip's second side
    :vartype second_side: list[tuple[float, float]]
    :ivar source: The strip and everything drawn for it
    :vartype source: _DrawStrip
    """

    first_side: Points
    second_side: Points
    source: _DrawStrip


class HexGridDrawComponent(DrawComponent):
    """
    DrawComponent that fills and outlines a set of hexes.

    Each hex has its own fill color, or None to draw only its outline. The
    layout places the hexes in the owner's local space, and the owner's
    transform places them in the world.

    Performance
    ===========

    Drawing is organized around strips (see HexStrip) rather than single
    hexes, and strips that are entirely off screen are skipped.

    The time to fill a polygon depends on its number of points times its
    height, so fills avoid the zigzag sides of strips where they can. The most
    common color is drawn first, under every filled hex. Those fills are free
    to cover parts of neighboring hexes, because the neighbors are either the
    same color or drawn afterward, so their sides can be straight. Other colors
    are drawn over them with exact shapes. A grid mostly of one color is
    therefore cheap, and one with a different color in every hex costs about
    one polygon per hex.

    Each strip outlines its first side and the edges between its hexes. Its
    second side is outlined by the strip next to it, except where there are no
    hexes.

    Strips are built when the hexes are given, at creation or by set_tiles(),
    which takes much longer than drawing them. To change a few hexes of a large
    grid often, draw them with a second, smaller grid on a higher layer.

    The screen positions of strips are kept until the hexes, the
    local-to-screen transform, or the surface size changes. A moving camera
    changes the transform every frame, so this only helps a still view.

    Instance Variables
    ==================

    :ivar outline_color: Color of hex outlines, or None for no outlines
    :vartype outline_color: tuple[int, int, int] or None
    :ivar outline_width: Width of hex outlines in pixels
    :vartype outline_width: int
    :ivar _layout: Places hexes in the owner's local space
    :vartype _layout: HexLayout
    :ivar _strips: Every strip and what is drawn for it
    :vartype _strips: list[_DrawStrip]
    :ivar _cached_view: Transform and surface size the screen strips were
                        computed with, or None if they must be recomputed
    :vartype _cached_view: tuple[Affine2D, tuple[int, int]] or None
    :ivar _screen_strips: The strips that are on screen
    :vartype _screen_strips: list[_ScreenStrip]
    """

    def __init__(self, transform: TransformComponent, layout: HexLayout,
                 tiles: Iterable[tuple[HexCoord, Color | None]],
                 outline_color: Color | None = None, outline_width: int = 1,
                 layer: int = 0) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param layout: Places hexes in the owner's local space
        :type layout: HexLayout
        :param tiles: Each hex to draw, with its fill color, or None to draw
                      only its outline. If a hex is repeated, the last is used.
        :type tiles: Iterable[tuple[HexCoord, tuple[int, int, int] or None]]
        :param outline_color: Color of hex outlines, or None for no outlines.
                              Defaults to None.
        :type outline_color: tuple[int, int, int] or None
        :param outline_width: Width of hex outlines in pixels. Defaults to 1.
        :type outline_width: int
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        """
        super().__init__(transform, layer)
        self.outline_color: Color | None = outline_color
        self.outline_width: int = outline_width
        self._layout: HexLayout = layout
        self._strips: list[_DrawStrip] = []
        self._cached_view: tuple[Affine2D, tuple[int, int]] | None = None
        self._screen_strips: list[_ScreenStrip] = []
        self.set_tiles(tiles)

    def set_tiles(self, tiles: Iterable[tuple[HexCoord, Color | None]]) -> None:
        """
        Replace the hexes drawn.

        :param tiles: Each hex to draw, with its fill color, or None to draw
                      only its outline. If a hex is repeated, the last is used.
        :type tiles: Iterable[tuple[HexCoord, tuple[int, int, int] or None]]
        """
        colors = dict(tiles)
        fill_colors = {coord: color for coord, color in colors.items() if color is not None}
        most_common = Counter(fill_colors.values()).most_common(1)
        base_color = most_common[0][0] if most_common else None

        self._strips = [
            _DrawStrip(strip,
                       _get_base_fills(strip, fill_colors, base_color),
                       _get_detail_fills(strip, fill_colors, base_color),
                       _get_open_edges(strip.second_neighbors, colors))
            for strip in build_hex_strips(self._layout, colors)
        ]
        self._cached_view = None

    def get_local_bounds(self) -> tuple[Vec2, Vec2]:
        """
        Get the smallest axis-aligned rectangle containing every hex.

        :returns: (minimum, maximum) corners in the owner's local space
        :rtype: tuple[Vec2, Vec2]
        :raises ValueError: If there are no hexes
        """
        if not self._strips:
            raise ValueError("Cannot get the bounds of an empty hex grid")

        strips = [draw_strip.strip for draw_strip in self._strips]
        minimum = Vec2(min(strip.minimum.x for strip in strips),
                       min(strip.minimum.y for strip in strips))
        maximum = Vec2(max(strip.maximum.x for strip in strips),
                       max(strip.maximum.y for strip in strips))
        return minimum, maximum

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Fill every hex on screen, then outline them.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        view = (local_to_screen, surface.get_size())
        if view != self._cached_view:
            self._screen_strips = self._get_screen_strips(*view)
            self._cached_view = view

        # Base fills can cover parts of hexes in other strips, so all of them
        # are drawn before any detail
        for strip in self._screen_strips:
            for fill in strip.source.base_fills:
                _draw_fill(surface, strip, fill)
        for strip in self._screen_strips:
            for fill in strip.source.detail_fills:
                _draw_fill(surface, strip, fill)

        if self.outline_color is None:
            return
        for strip in self._screen_strips:
            pygame.draw.lines(surface, self.outline_color, False,
                              _get_comb(strip.first_side, strip.second_side), self.outline_width)
            for edges in strip.source.open_edges:
                pygame.draw.lines(surface, self.outline_color, False,
                                  strip.second_side[edges], self.outline_width)

    def _get_screen_strips(self, local_to_screen: Affine2D,
                           surface_size: tuple[int, int]) -> list[_ScreenStrip]:
        """
        Find the strips that are on screen, and their screen positions.

        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        :param surface_size: Width and height of the surface in pixels
        :type surface_size: tuple[int, int]
        :returns: The strips that are at least partly on screen
        :rtype: list[_ScreenStrip]
        """
        width, height = surface_size
        # Outlines extend past the hexes by up to their width
        margin = self.outline_width

        screen_strips = []
        for draw_strip in self._strips:
            strip = draw_strip.strip
            minimum, maximum = local_to_screen.transform_bounds(strip.minimum, strip.maximum)
            if (maximum.x < -margin or minimum.x > width + margin
                    or maximum.y < -margin or minimum.y > height + margin):
                continue
            screen_strips.append(_ScreenStrip(local_to_screen.transform_points(strip.first_side),
                                              local_to_screen.transform_points(strip.second_side),
                                              draw_strip))
        return screen_strips


def _draw_fill(surface: pygame.Surface, strip: _ScreenStrip, fill: _Fill) -> None:
    """
    Draw one filled polygon.

    :param surface: The surface to draw onto
    :type surface: pygame.Surface
    :param strip: The strip the fill belongs to
    :type strip: _ScreenStrip
    :param fill: The fill
    :type fill: _Fill
    """
    first_side, second_side = strip.first_side, strip.second_side
    points = [first_side[position] for position in fill.first_positions]
    points += [second_side[position] for position in fill.second_positions]
    pygame.draw.polygon(surface, fill.color, points)


def _get_base_fills(strip: HexStrip, fill_colors: dict[HexCoord, Color],
                    base_color: Color | None) -> list[_Fill]:
    """
    Get the fills to draw under a strip's hexes in the most common color.

    Covers every filled hex, whatever its color, since the others are drawn
    over it.

    :param strip: The strip
    :type strip: HexStrip
    :param fill_colors: The fill color of each hex that has one
    :type fill_colors: dict[HexCoord, tuple[int, int, int]]
    :param base_color: The grid's most common color, or None if nothing is filled
    :type base_color: tuple[int, int, int] or None
    :returns: One fill for each unbroken stretch of filled hexes
    :rtype: list[_Fill]
    """
    fills = []
    start = 0
    for is_filled, coords in groupby(strip.coords, key=fill_colors.__contains__):
        end = start + len(list(coords))
        if is_filled:
            first = _get_straightened_positions(strip.first_neighbors, start, end, fill_colors)
            second = _get_straightened_positions(strip.second_neighbors, start, end, fill_colors)
            fills.append(_Fill(base_color, first, second[::-1]))
        start = end
    return fills


def _get_detail_fills(strip: HexStrip, fill_colors: dict[HexCoord, Color],
                      base_color: Color | None) -> list[_Fill]:
    """
    Get the fills for a strip's hexes that are not the most common color.

    :param strip: The strip
    :type strip: HexStrip
    :param fill_colors: The fill color of each hex that has one
    :type fill_colors: dict[HexCoord, tuple[int, int, int]]
    :param base_color: The grid's most common color, or None if nothing is filled
    :type base_color: tuple[int, int, int] or None
    :returns: One fill for each stretch of hexes with the same color
    :rtype: list[_Fill]
    """
    fills = []
    start = 0
    for color, coords in groupby(strip.coords, key=fill_colors.get):
        end = start + len(list(coords))
        if color is not None and color != base_color:
            positions = list(range(2 * start, 2 * end + 1))
            fills.append(_Fill(color, positions, positions[::-1]))
        start = end
    return fills


def _get_straightened_positions(neighbors: list[HexCoord], start: int, end: int,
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
    :param start: Index in the strip of the first hex to cover
    :type start: int
    :param end: Index in the strip after the last hex to cover
    :type end: int
    :param filled: The hexes that have a fill color
    :type filled: Container[HexCoord]
    :returns: Positions along the side, in order
    :rtype: list[int]
    """
    # Notches are at even positions, not counting the ends of the stretch. The
    # edge before a notch belongs to the hex across from it.
    kept_notches = {position for position in range(2 * start + 2, 2 * end, 2)
                    if neighbors[position - 1] not in filled}
    # Both ends and the tips beside them are always needed
    kept = {2 * start, 2 * start + 1, 2 * end - 1, 2 * end}
    for notch in kept_notches:
        kept.update((notch - 1, notch, notch + 1))
    return sorted(kept)


def _get_open_edges(neighbors: list[HexCoord], coords: Container[HexCoord]) -> list[slice]:
    """
    Find the stretches of a strip's side that have no hexes across them.

    :param neighbors: The hex position across each edge of the side
    :type neighbors: list[HexCoord]
    :param coords: Every hex in the grid
    :type coords: Container[HexCoord]
    :returns: Each stretch, as a slice of the side's points
    :rtype: list[slice]
    """
    stretches = []
    start = 0
    for is_covered, edges in groupby(neighbors, key=coords.__contains__):
        end = start + len(list(edges))
        if not is_covered:
            # Edge i joins points i and i + 1, so a stretch has one more point
            # than it has edges
            stretches.append(slice(start, end + 1))
        start = end
    return stretches


def _get_comb(first_side: Points, second_side: Points) -> Points:
    """
    Get one path along a strip's first side and every edge across the strip.

    The path is shaped like a comb. At each point where hexes meet, it crosses
    to the second side and back before moving on.

    :param first_side: Points along the strip's first side
    :type first_side: list[tuple[float, float]]
    :param second_side: Points along the strip's second side
    :type second_side: list[tuple[float, float]]
    :returns: The path's points
    :rtype: list[tuple[float, float]]
    """
    # Hexes meet at even points. Each of those contributes three points to the
    # path, followed by the odd point between it and the next. Assigning whole
    # slices fills the path without a Python loop over its points.
    meeting_points = first_side[::2]
    comb = [(0.0, 0.0)] * (4 * len(meeting_points) - 1)
    comb[0::4] = meeting_points
    comb[1::4] = second_side[::2]
    comb[2::4] = meeting_points
    comb[3::4] = first_side[1::2]
    return comb
