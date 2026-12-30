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
    assert surface.get_at((30, 50))[:3] == BLUE


def test_outline_can_be_replaced_and_removed() -> None:
    drawing = PolygonDrawComponent(TransformComponent(), BAR, RED)
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    surface = pygame.Surface((SIZE, SIZE))
    for color, expected in [(BLUE, BLUE), (None, RED)]:
        before = drawing.appearance
        drawing.set_outline(color, 2)
        assert drawing.appearance != before
        drawing.draw(surface, camera.world_to_screen)
        assert surface.get_at((30, 50))[:3] == expected


def test_off_screen_polygon_draws_nothing() -> None:
    surface = draw(TransformComponent(Vec2(50.0, 0.0)), outline_color=BLUE)
    assert pygame.image.tobytes(surface, "RGB") == bytes(SIZE * SIZE * 3)


def test_needs_three_points() -> None:
    with pytest.raises(ValueError):
        PolygonDrawComponent(TransformComponent(), BAR[:2], RED)
