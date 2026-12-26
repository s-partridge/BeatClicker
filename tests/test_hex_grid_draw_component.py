"""Tests for HexGridDrawComponent."""

import math

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation
from beatclicker.engine.math import Vec2

SQRT3 = math.sqrt(3.0)
UNIT_LAYOUT = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))

SIZE = 100
RED = (255, 0, 0)
BLUE = (0, 0, 255)
BLACK = (0, 0, 0)


def make_grid(tiles: list[tuple[HexCoord, tuple[int, int, int]]],
              outline_color: tuple[int, int, int] | None = None,
              outline_width: int = 1) -> HexGridDrawComponent:
    """Create a grid drawable at the world origin with a unit layout."""
    return HexGridDrawComponent(TransformComponent(), UNIT_LAYOUT, tiles,
                                outline_color=outline_color, outline_width=outline_width)


def make_world_to_screen() -> CameraComponent:
    """Create a camera centered on the origin, 20 pixels per world unit."""
    return CameraComponent(zoom=20.0, viewport_size=Vec2(SIZE, SIZE))


def count_pixels(surface: pygame.Surface, color: tuple[int, int, int]) -> int:
    """Count the pixels of an exact color."""
    total = 0
    for x in range(surface.get_width()):
        for y in range(surface.get_height()):
            if surface.get_at((x, y))[:3] == color:
                total += 1
    return total


# --- Bounds ---

def test_bounds_of_single_pointy_hex() -> None:
    """A unit pointy-top hex spans sqrt(3)/2 either side of center and 1 above and below."""
    minimum, maximum = make_grid([(HexCoord(0, 0), RED)]).get_local_bounds()
    assert minimum.to_tuple() == pytest.approx((-SQRT3 / 2.0, -1.0))
    assert maximum.to_tuple() == pytest.approx((SQRT3 / 2.0, 1.0))


def test_bounds_cover_every_hex() -> None:
    """The hex to the right of the origin is centered sqrt(3) further right."""
    grid = make_grid([(HexCoord(0, 0), RED), (HexCoord(1, 0), RED)])
    minimum, maximum = grid.get_local_bounds()
    assert minimum.x == pytest.approx(-SQRT3 / 2.0)
    assert maximum.x == pytest.approx(SQRT3 + SQRT3 / 2.0)


def test_empty_grid_has_no_bounds() -> None:
    with pytest.raises(ValueError):
        make_grid([]).get_local_bounds()


# --- Drawing ---

def test_fills_hex_with_its_color() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == RED
    assert surface.get_at((1, 1))[:3] == BLACK


def test_outline_is_drawn_around_fill() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)], outline_color=BLUE, outline_width=2)

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == RED
    assert count_pixels(surface, BLUE) > 0


def test_no_outline_by_default() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert count_pixels(surface, BLUE) == 0


def test_invisible_grid_draws_nothing() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])
    grid.visible = False

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert count_pixels(surface, RED) == 0


# --- Caching ---

def test_screen_positions_reused_while_view_is_unchanged() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])
    camera = make_world_to_screen()

    grid.draw(surface, camera.world_to_screen)
    first = grid._screen_polygons
    grid.draw(surface, camera.world_to_screen)

    assert grid._screen_polygons is first


def test_screen_positions_recomputed_when_view_changes() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])
    camera = make_world_to_screen()

    grid.draw(surface, camera.world_to_screen)
    first = grid._screen_polygons
    camera.position = Vec2(1.0, 0.0)
    grid.draw(surface, camera.world_to_screen)

    assert grid._screen_polygons is not first


# --- Outline-only hexes and replacing hexes ---

def test_hex_without_color_draws_only_its_outline() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), None)], outline_color=BLUE, outline_width=2)

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == BLACK
    assert count_pixels(surface, BLUE) > 0


def test_set_tiles_replaces_the_hexes() -> None:
    """The hex at (1, 0) is centered sqrt(3) units, or about 35 pixels, right of center."""
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])
    camera = make_world_to_screen()
    grid.draw(surface, camera.world_to_screen)

    grid.set_tiles([(HexCoord(1, 0), BLUE)])
    surface.fill(BLACK)
    grid.draw(surface, camera.world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == BLACK
    assert surface.get_at((SIZE // 2 + 35, SIZE // 2))[:3] == BLUE


def test_set_tiles_updates_bounds() -> None:
    grid = make_grid([(HexCoord(0, 0), RED)])
    grid.set_tiles([(HexCoord(1, 0), RED)])
    minimum, _ = grid.get_local_bounds()
    assert minimum.x == pytest.approx(SQRT3 / 2.0)


def test_set_tiles_to_nothing_draws_nothing() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)])
    grid.set_tiles([])
    grid.draw(surface, make_world_to_screen().world_to_screen)
    assert count_pixels(surface, RED) == 0
