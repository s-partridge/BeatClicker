"""
Drawable for a single polygon.

Classes:
    PolygonDrawComponent: DrawComponent that fills and outlines a polygon
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Sequence

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2


class PolygonDrawComponent(DrawComponent):
    """
    DrawComponent that fills and outlines a polygon.

    The points are in the owner's local space, so the polygon moves, turns, and
    scales with its owner. It is not drawn when it is off screen. The outline goes
    around the outside of the polygon.

    Instance Variables
    ==================

    :ivar _points: The polygon's corners, in local space
    :vartype _points: list[tuple[float, float]]
    :ivar _color: Fill color
    :vartype _color: tuple[int, int, int]
    :ivar _outline_color: Outline color, or None for no outline
    :vartype _outline_color: tuple[int, int, int] or None
    :ivar _outline_width: Width of the outline in pixels
    :vartype _outline_width: int
    """

    def __init__(self, transform: TransformComponent, points: Sequence[Vec2],
                 color: tuple[int, int, int],
                 outline_color: tuple[int, int, int] | None = None, outline_width: int = 1,
                 layer: int = 0) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param points: The polygon's corners, in local space
        :type points: Sequence[Vec2]
        :param color: Fill color
        :type color: tuple[int, int, int]
        :param outline_color: Outline color, or None for no outline. Defaults to
                              None.
        :type outline_color: tuple[int, int, int] or None
        :param outline_width: Width of the outline in pixels. Defaults to 1.
        :type outline_width: int
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        :raises ValueError: If there are fewer than three points
        """
        super().__init__(transform, layer)
        if len(points) < 3:
            raise ValueError(f"A polygon needs at least 3 points, got {len(points)}")
        self._points: list[tuple[float, float]] = [point.to_tuple() for point in points]
        self._color: tuple[int, int, int] = color
        self._outline_color: tuple[int, int, int] | None = outline_color
        self._outline_width: int = outline_width

    @property
    def color(self) -> tuple[int, int, int]:
        """
        Get or set the fill color.

        :returns: The color
        :rtype: tuple[int, int, int]
        """
        return self._color

    @color.setter
    def color(self, color: tuple[int, int, int]) -> None:
        if color != self._color:
            self._color = color
            self._mark_changed()

    def set_outline(self, color: tuple[int, int, int] | None, width: int = 1) -> None:
        """
        Replace the outline.

        :param color: Outline color, or None for no outline
        :type color: tuple[int, int, int] or None
        :param width: Width of the outline in pixels. Defaults to 1.
        :type width: int
        """
        if (color, width) != (self._outline_color, self._outline_width):
            self._outline_color = color
            self._outline_width = width
            self._mark_changed()

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Draw the outline, then the fill inside it.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        points = local_to_screen.transform_points_to_pixels(self._points)
        clip = surface.get_clip()
        margin = self._outline_width
        xs, ys = zip(*points)
        if (max(xs) < clip.left - margin or min(xs) > clip.right + margin
                or max(ys) < clip.top - margin or min(ys) > clip.bottom + margin):
            return

        # pygame rounds the edges of a filled polygon differently from the lines of
        # an outlined one, so a fill sticks out past its own outline in places.
        # Filling the same shape in the outline color, moved a little each way,
        # makes an outline that always matches.
        if self._outline_color is not None:
            for dx, dy in _get_outline_offsets(self._outline_width):
                pygame.draw.polygon(surface, self._outline_color,
                                    [(x + dx, y + dy) for x, y in points])
        pygame.draw.polygon(surface, self._color, points)


@lru_cache(maxsize=None)
def _get_outline_offsets(width: int) -> tuple[tuple[int, int], ...]:
    """
    Get how far to move a shape, each way, so that copies of it form an outline.

    :param width: Width of the outline in pixels
    :type width: int
    :returns: (x, y) offsets in pixels, up to the width away
    :rtype: tuple[tuple[int, int], ...]
    """
    offsets = []
    for distance in range(1, width + 1):
        offsets += [(distance, 0), (-distance, 0), (0, distance), (0, -distance)]
        # Diagonal copies round the corners of a wide outline. At one pixel, they
        # make no visible difference, and take as long to draw as the others.
        if distance > 1:
            diagonal = round(distance * math.sqrt(0.5))
            offsets += [(x, y) for x in (-diagonal, diagonal) for y in (-diagonal, diagonal)]
    return tuple(offsets)
