"""Tests for PolygonDrawComponent."""

import math

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.polygon_draw_component import PolygonDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Vec2

SIZE = 100
RED = (255, 0, 0)
BLUE = (0, 0, 255)
BLACK = (0, 0, 0)

# A rectangle 4 units wide and 1 unit tall
BAR = [Vec2(-2.0, -0.5), Vec2(2.0, -0.5), Vec2(2.0, 0.5), Vec2(-2.0, 0.5)]


def draw(transform: TransformComponent, **settings) -> pygame.Surface:
    """Draw a red bar at 10 pixels per unit, with the origin in the middle."""
    surface = pygame.Surface((SIZE, SIZE))
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    PolygonDrawComponent(transform, BAR, RED, **settings).draw(surface, camera.world_to_screen)
    return surface


def test_fills_the_polygon() -> None:
    surface = draw(TransformComponent())
    assert surface.get_at((50, 50))[:3] == RED
    assert surface.get_at((65, 50))[:3] == RED
    assert surface.get_at((50, 65))[:3] == BLACK


def test_turns_with_its_owner() -> None:
    surface = draw(TransformComponent(rotation=math.pi / 2.0))
    assert surface.get_at((50, 65))[:3] == RED
    assert surface.get_at((65, 50))[:3] == BLACK


def test_outline_is_drawn_around_the_fill() -> None:
    surface = draw(TransformComponent(), outline_color=BLUE, outline_width=2)
    assert surface.get_at((50, 50))[:3] == RED
    assert surface.get_at((30, 50))[:3] == RED
    assert surface.get_at((29, 50))[:3] == surface.get_at((28, 50))[:3] == BLUE
    assert surface.get_at((27, 50))[:3] == BLACK


# Slanted sides, which is where a fill and an outline can disagree by a pixel
ARROW = [Vec2(0.0, 3.3), Vec2(1.7, -2.6), Vec2(0.0, -1.1), Vec2(-1.7, -2.6)]


@pytest.mark.parametrize("rotation", [0.0, 0.4, 1.3, 2.9])
@pytest.mark.parametrize("width", [1, 2, 3])
def test_fill_never_reaches_past_the_outline(rotation: float, width: int) -> None:
    """Every pixel beside the fill is part of the fill or the outline."""
    surface = pygame.Surface((SIZE, SIZE))
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    drawing = PolygonDrawComponent(TransformComponent(rotation=rotation), ARROW, RED,
                                   outline_color=BLUE, outline_width=width)
    drawing.draw(surface, camera.world_to_screen)
    filled = [(x, y) for x in range(SIZE) for y in range(SIZE)
              if surface.get_at((x, y))[:3] == RED]
    assert filled
    for x, y in filled:
        for beside in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]:
            assert surface.get_at(beside)[:3] != BLACK


def test_outline_can_be_replaced_and_removed() -> None:
    drawing = PolygonDrawComponent(TransformComponent(), BAR, RED)
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    for color, expected in [(BLUE, BLUE), (None, BLACK)]:
        before = drawing.appearance
        drawing.set_outline(color, 2)
        assert drawing.appearance != before
        surface = pygame.Surface((SIZE, SIZE))
        drawing.draw(surface, camera.world_to_screen)
        assert surface.get_at((29, 50))[:3] == expected


def test_off_screen_polygon_draws_nothing() -> None:
    surface = draw(TransformComponent(Vec2(50.0, 0.0)), outline_color=BLUE)
    assert pygame.image.tobytes(surface, "RGB") == bytes(SIZE * SIZE * 3)


def test_needs_three_points() -> None:
    with pytest.raises(ValueError):
        PolygonDrawComponent(TransformComponent(), BAR[:2], RED)
