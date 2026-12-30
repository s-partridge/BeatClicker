"""
Drawable for lines.

Classes:
    LineDrawComponent: DrawComponent that draws any number of lines
"""

from __future__ import annotations

from itertools import chain
from typing import Iterable, Sequence

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2


class LineDrawComponent(DrawComponent):
    """
    DrawComponent that draws any number of lines, all in one color.

    A line can have any number of points, and is closed if it ends where it
    starts. The points are in the owner's local space. The width is in pixels, so
    lines look equally wide at any zoom.

    Each line takes one call to draw, whatever its length, so a few long lines
    are faster than many short ones.

    Instance Variables
    ==================

    :ivar _color: Color of the lines
    :vartype _color: tuple[int, int, int]
    :ivar _width: Width of the lines in pixels
    :vartype _width: int
    :ivar _points: The points of every line, one line after another
    :vartype _points: list[tuple[float, float]]
    :ivar _spans: Which of the points each line has
    :vartype _spans: list[slice]
    """

    def __init__(self, transform: TransformComponent, color: tuple[int, int, int],
                 width: int = 1, layer: int = 0) -> None:
        """
        Initialize the drawable with no lines.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param color: Color of the lines
        :type color: tuple[int, int, int]
        :param width: Width of the lines in pixels. Defaults to 1.
        :type width: int
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        """
        super().__init__(transform, layer)
        self._color: tuple[int, int, int] = color
        self._width: int = width
        self._points: list[tuple[float, float]] = []
        self._spans: list[slice] = []

    def set_lines(self, lines: Iterable[Sequence[Vec2]]) -> None:
        """
        Replace the lines drawn.

        :param lines: The points of each line, in local space
        :type lines: Iterable[Sequence[Vec2]]
        :raises ValueError: If a line has fewer than two points
        """
        lines = list(lines)
        if any(len(line) < 2 for line in lines):
            raise ValueError("A line needs at least 2 points")
        self._points = [point.to_tuple() for point in chain.from_iterable(lines)]
        self._spans = []
        start = 0
        for line in lines:
            self._spans.append(slice(start, start + len(line)))
            start += len(line)
        self._mark_changed()

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Draw every line.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        # Transforming every point at once takes far fewer calls than doing it
        # line by line
        points = local_to_screen.transform_points_to_pixels(self._points)
        for span in self._spans:
            pygame.draw.lines(surface, self._color, False, points[span], self._width)
