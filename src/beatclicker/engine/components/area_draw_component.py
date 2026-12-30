"""
Drawable for translucent areas.

Classes:
    AreaDrawComponent: DrawComponent that tints everything inside closed lines
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

TRANSPARENT = (0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class _Loop:
    """
    A closed line around an area, or around a hole in one.

    :ivar points: The points, in local space
    :vartype points: list[tuple[float, float]]
    :ivar is_hole: Whether the inside is left out
    :vartype is_hole: bool
    """

    points: list[tuple[float, float]]
    is_hole: bool


class AreaDrawComponent(DrawComponent):
    """
    DrawComponent that tints everything inside closed lines with one color.

    Lines that go around clockwise, as seen in the world, enclose an area. Lines
    that go the other way are holes in one. This is how HexBoard.get_border()
    gives them. The points are in the owner's local space.

    Every pixel that is tinted has to be blended with what is under it, so the
    cost depends on how much of the screen the areas cover.

    Instance Variables
    ==================

    :ivar _color: Color and opacity of the tint, as red, green, blue, and alpha
    :vartype _color: tuple[int, int, int, int]
    :ivar _loops: The lines, from the largest to the smallest
    :vartype _loops: list[_Loop]
    :ivar _tint: Where areas are drawn before being blended, or None before they
                 are first drawn
    :vartype _tint: pygame.Surface or None
    """

    def __init__(self, transform: TransformComponent, color: tuple[int, int, int],
                 opacity: float, layer: int = 0) -> None:
        """
        Initialize the drawable with no areas.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param color: Color of the tint
        :type color: tuple[int, int, int]
        :param opacity: How much the tint hides what is under it, from 0 for not
                        at all to 1 for completely
        :type opacity: float
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        :raises ValueError: If opacity is not between 0 and 1
        """
        super().__init__(transform, layer)
        if not 0.0 <= opacity <= 1.0:
            raise ValueError(f"Opacity must be from 0 to 1, got {opacity}")
        self._color: tuple[int, int, int, int] = (*color, round(255 * opacity))
        self._loops: list[_Loop] = []
        self._tint: pygame.Surface | None = None

    def set_areas(self, lines: Iterable[Sequence[Vec2]]) -> None:
        """
        Replace the areas drawn.

        :param lines: The points of each closed line, in local space
        :type lines: Iterable[Sequence[Vec2]]
        :raises ValueError: If a line has fewer than three points
        """
        loops = []
        for line in lines:
            if len(line) < 3:
                raise ValueError("An area needs at least 3 points")
            # In a world where y points up, the sum is negative for a clockwise
            # line
            doubled_area = sum(line[index - 1].cross(point) for index, point in enumerate(line))
            loops.append((abs(doubled_area),
                          _Loop([point.to_tuple() for point in line], doubled_area > 0.0)))
        # A hole is smaller than the area around it, and an area inside a hole is
        # smaller still, so drawing the largest first gets all of them right
        loops.sort(key=_get_size, reverse=True)
        self._loops = [loop for _, loop in loops]
        self._mark_changed()

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Tint every area.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        if not self._loops:
            return
        polygons = [local_to_screen.transform_points_to_pixels(loop.points)
                    for loop in self._loops]
        xs, ys = zip(*(point for polygon in polygons for point in polygon))
        covered = pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
        covered = covered.clip(surface.get_clip())
        if not covered:
            return

        # pygame's polygons replace pixels instead of blending with them, so they
        # are drawn on a transparent surface, which is then blended. This also
        # lets holes be cut out of it.
        if self._tint is None or self._tint.get_size() != surface.get_size():
            self._tint = pygame.Surface(surface.get_size(), pygame.SRCALPHA, 32)
        self._tint.set_clip(covered)
        self._tint.fill(TRANSPARENT)
        for loop, polygon in zip(self._loops, polygons):
            pygame.draw.polygon(self._tint, TRANSPARENT if loop.is_hole else self._color, polygon)
        surface.blit(self._tint, covered, covered)


def _get_size(item: tuple[float, _Loop]) -> float:
    """
    Get the size of a loop, for sorting.

    :param item: The size and the loop
    :type item: tuple[float, _Loop]
    :returns: The size
    :rtype: float
    """
    return item[0]
