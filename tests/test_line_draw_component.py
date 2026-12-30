"""Tests for LineDrawComponent."""

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.line_draw_component import LineDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Vec2

SIZE = 100
RED = (255, 0, 0)
BLACK = (0, 0, 0)

# Two lines, 4 units long, one above the other
UPPER = [Vec2(-2.0, 2.0), Vec2(2.0, 2.0)]
LOWER = [Vec2(-2.0, -2.0), Vec2(2.0, -2.0)]


def draw(drawing: LineDrawComponent) -> pygame.Surface:
    """Draw at 10 pixels per unit, with the origin in the middle."""
    surface = pygame.Surface((SIZE, SIZE))
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    drawing.draw(surface, camera.world_to_screen)
    return surface


def is_blank(surface: pygame.Surface) -> bool:
    """Check whether nothing was drawn."""
    return pygame.image.tobytes(surface, "RGB") == bytes(SIZE * SIZE * 3)


def test_draws_nothing_at_first() -> None:
    assert is_blank(draw(LineDrawComponent(TransformComponent(), RED)))


def test_lines_are_not_joined_to_each_other() -> None:
    drawing = LineDrawComponent(TransformComponent(), RED)
    drawing.set_lines([UPPER, LOWER])
    surface = draw(drawing)
    assert surface.get_at((50, 30))[:3] == RED
    assert surface.get_at((50, 70))[:3] == RED
    assert all(surface.get_at((x, 50))[:3] == BLACK for x in range(SIZE))


def test_line_can_turn_corners_and_close() -> None:
    drawing = LineDrawComponent(TransformComponent(), RED)
    drawing.set_lines([[*UPPER, *reversed(LOWER), UPPER[0]]])
    surface = draw(drawing)
    for point in [(50, 30), (70, 50), (50, 70), (30, 50)]:
        assert surface.get_at(point)[:3] == RED
    assert surface.get_at((50, 50))[:3] == BLACK


def test_lines_move_with_their_owner() -> None:
    drawing = LineDrawComponent(TransformComponent(Vec2(0.0, 1.0)), RED)
    drawing.set_lines([UPPER])
    assert draw(drawing).get_at((50, 20))[:3] == RED


def test_new_lines_replace_old_ones() -> None:
    drawing = LineDrawComponent(TransformComponent(), RED)
    drawing.set_lines([UPPER])
    before = drawing.appearance
    drawing.set_lines([])
    assert drawing.appearance != before
    assert is_blank(draw(drawing))


def test_off_screen_lines_draw_nothing() -> None:
    drawing = LineDrawComponent(TransformComponent(Vec2(50.0, 0.0)), RED)
    drawing.set_lines([UPPER, LOWER])
    assert is_blank(draw(drawing))


def test_line_needs_two_points() -> None:
    with pytest.raises(ValueError):
        LineDrawComponent(TransformComponent(), RED).set_lines([UPPER, UPPER[:1]])
