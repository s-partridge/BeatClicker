"""
Drawable for a set of colored hexes.

Classes:
    HexGridDrawComponent: DrawComponent that fills and outlines hexes
"""

from __future__ import annotations

from typing import Iterable

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

# An RGB color with components from 0 to 255
Color = tuple[int, int, int]


class HexGridDrawComponent(DrawComponent):
    """
    DrawComponent that fills and outlines a set of hexes.

    Each hex has its own fill color, or None to draw only its outline. The
    layout places the hexes in the owner's local space, and the owner's
    transform places them in the world.

    Hex corners are computed when the hexes are given, at creation or by
    set_tiles(). Their screen positions are recomputed only when the hexes or
    the local-to-screen transform change, such as when the camera moves, so a
    still view does not repeat the work each frame.

    Instance Variables
    ==================

    :ivar outline_color: Color of hex outlines, or None for no outlines
    :vartype outline_color: tuple[int, int, int] or None
    :ivar outline_width: Width of hex outlines in pixels
    :vartype outline_width: int
    :ivar _layout: Places hexes in the owner's local space
    :vartype _layout: HexLayout
    :ivar _tiles: Corner points in local space and fill color for each hex
    :vartype _tiles: list[tuple[list[Vec2], tuple[int, int, int] or None]]
    :ivar _cached_transform: Transform the screen polygons were computed with,
                             or None if they must be recomputed
    :vartype _cached_transform: Affine2D or None
    :ivar _screen_polygons: Screen corner points and fill color for each hex
    :vartype _screen_polygons: list[tuple[list[tuple[float, float]], tuple[int, int, int] or None]]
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
                      only its outline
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
        self._tiles: list[tuple[list[Vec2], Color | None]] = []
        self._cached_transform: Affine2D | None = None
        self._screen_polygons: list[tuple[list[tuple[float, float]], Color | None]] = []
        self.set_tiles(tiles)

    def set_tiles(self, tiles: Iterable[tuple[HexCoord, Color | None]]) -> None:
        """
        Replace the hexes drawn.

        :param tiles: Each hex to draw, with its fill color, or None to draw
                      only its outline
        :type tiles: Iterable[tuple[HexCoord, tuple[int, int, int] or None]]
        """
        self._tiles = [(self._layout.get_corners(coord), color) for coord, color in tiles]
        self._cached_transform = None

    def get_local_bounds(self) -> tuple[Vec2, Vec2]:
        """
        Get the smallest axis-aligned rectangle containing every hex.

        :returns: (minimum, maximum) corners in the owner's local space
        :rtype: tuple[Vec2, Vec2]
        :raises ValueError: If there are no hexes
        """
        if not self._tiles:
            raise ValueError("Cannot get the bounds of an empty hex grid")

        corners = [corner for tile_corners, _ in self._tiles for corner in tile_corners]
        minimum = Vec2(min(corner.x for corner in corners), min(corner.y for corner in corners))
        maximum = Vec2(max(corner.x for corner in corners), max(corner.y for corner in corners))
        return minimum, maximum

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Fill and outline each hex.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        if self._cached_transform is None or local_to_screen != self._cached_transform:
            self._screen_polygons = [
                ([local_to_screen.transform_point(corner).to_tuple() for corner in corners], color)
                for corners, color in self._tiles
            ]
            self._cached_transform = local_to_screen

        for points, color in self._screen_polygons:
            if color is not None:
                pygame.draw.polygon(surface, color, points)
            if self.outline_color is not None:
                pygame.draw.polygon(surface, self.outline_color, points, self.outline_width)
