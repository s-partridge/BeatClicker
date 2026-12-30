"""Tests for AreaDrawComponent."""

import pygame
import pytest

from beatclicker.engine.components.area_draw_component import AreaDrawComponent
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_ring
from beatclicker.engine.hex_board import HexBoard
from beatclicker.engine.math import Vec2

SIZE = 100
WHITE = (255, 255, 255)
BACKGROUND = (100, 100, 100)

# Halfway from the background to white, give or take rounding
TINTED = 177


def make_square(half_width: float) -> list[Vec2]:
    """Make a closed, clockwise square around the origin."""
    corners = [Vec2(-half_width, half_width), Vec2(half_width, half_width),
               Vec2(half_width, -half_width), Vec2(-half_width, -half_width)]
    return [*corners, corners[0]]


def draw(lines: list[list[Vec2]], transform: TransformComponent | None = None) -> pygame.Surface:
    """Tint areas halfway to white, at 10 pixels per unit, with the origin in the middle."""
    surface = pygame.Surface((SIZE, SIZE))
    surface.fill(BACKGROUND)
    camera = CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))
    drawing = AreaDrawComponent(transform or TransformComponent(), WHITE, 0.5)
    drawing.set_areas(lines)
    drawing.draw(surface, camera.world_to_screen)
    return surface


def is_tinted(surface: pygame.Surface, point: tuple[int, int]) -> bool:
    """Check that a pixel is either tinted once or not at all, and which."""
    level = surface.get_at(point)[0]
    assert level == BACKGROUND[0] or abs(level - TINTED) <= 2
    return level != BACKGROUND[0]


def test_nothing_is_tinted_without_areas() -> None:
    surface = draw([])
    assert not is_tinted(surface, (50, 50))


def test_only_the_inside_is_tinted() -> None:
    surface = draw([make_square(2.0)])
    assert is_tinted(surface, (50, 50))
    assert is_tinted(surface, (65, 50))
    assert not is_tinted(surface, (75, 50))


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 0, 2)])
def test_holes_and_areas_inside_them(order: tuple[int, int, int]) -> None:
    """Lines can be given in any order."""
    lines = [make_square(4.0), make_square(3.0)[::-1], make_square(1.0)]
    surface = draw([lines[index] for index in order])
    assert is_tinted(surface, (50, 50))
    assert not is_tinted(surface, (70, 50))
    assert is_tinted(surface, (85, 50))


def test_area_larger_than_the_screen_tints_all_of_it() -> None:
    surface = draw([make_square(100.0)])
    assert all(is_tinted(surface, point) for point in [(0, 0), (99, 0), (50, 50), (99, 99)])


def test_off_screen_area_tints_nothing() -> None:
    surface = draw([make_square(2.0)], TransformComponent(Vec2(50.0, 0.0)))
    assert not any(is_tinted(surface, (x, 50)) for x in range(SIZE))


def test_borders_of_places_are_areas_and_holes() -> None:
    """A ring of hexes around one that is left out."""
    layout = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))
    center = HexCoord(0, 0)
    ring = get_ring(center, 1)
    board = HexBoard(layout, [center, *ring])
    surface = draw(board.get_border(board.get_place(coord) for coord in ring))
    assert not is_tinted(surface, (50, 50))
    assert is_tinted(surface, (50 + round(3.0 ** 0.5 * 10.0), 50))


def test_area_needs_three_points() -> None:
    with pytest.raises(ValueError):
        draw([make_square(1.0)[:2]])


@pytest.mark.parametrize("opacity", [-0.1, 1.1])
def test_opacity_has_limits(opacity: float) -> None:
    with pytest.raises(ValueError):
        AreaDrawComponent(TransformComponent(), WHITE, opacity)
