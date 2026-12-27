"""Tests for HexGridDrawComponent."""

import math

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius
from beatclicker.engine.math import Affine2D, Vec2

SQRT3 = math.sqrt(3.0)
UNIT_LAYOUT = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))

SIZE = 100
LARGE_SIZE = 400
RED = (255, 0, 0)
GREEN = (0, 255, 0)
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


def make_large_camera() -> CameraComponent:
    """Create a camera for a larger surface that fits a radius-3 grid at any rotation."""
    return CameraComponent(zoom=30.0, viewport_size=Vec2(LARGE_SIZE, LARGE_SIZE))


def count_pixels(surface: pygame.Surface, color: tuple[int, int, int]) -> int:
    """Count the pixels of an exact color."""
    total = 0
    for x in range(surface.get_width()):
        for y in range(surface.get_height()):
            if surface.get_at((x, y))[:3] == color:
                total += 1
    return total


def has_color_near(surface: pygame.Surface, point: Vec2, color: tuple[int, int, int]) -> bool:
    """
    Check for a color within a pixel of a point. pygame truncates coordinates
    to whole pixels, so a line can be drawn slightly off its exact position.
    """
    center_x, center_y = round(point.x), round(point.y)
    return any(surface.get_at((x, y))[:3] == color
               for x in range(center_x - 1, center_x + 2)
               for y in range(center_y - 1, center_y + 2))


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


# --- Drawing many hexes ---

# Colors chosen so that neighbors in a strip sometimes match and sometimes do
# not, with some hexes left unfilled
MIXED_COLORS = [RED, RED, BLUE, None, GREEN]


@pytest.mark.parametrize("orientation", list(HexOrientation))
@pytest.mark.parametrize("rotation", [0.0, 0.4])
def test_every_hex_has_its_own_color(orientation: HexOrientation, rotation: float) -> None:
    layout = HexLayout(orientation, Vec2(1.0, 1.0))
    hexes = get_hexes_in_radius(HexCoord(0, 0), 3)
    tiles = [(coord, MIXED_COLORS[index % len(MIXED_COLORS)])
             for index, coord in enumerate(hexes)]
    transform = TransformComponent(rotation=rotation)
    camera = make_large_camera()
    surface = pygame.Surface((LARGE_SIZE, LARGE_SIZE))

    HexGridDrawComponent(transform, layout, tiles).draw(surface, camera.world_to_screen)

    local_to_screen = camera.world_to_screen @ transform.local_to_world
    for coord, color in tiles:
        center = local_to_screen.transform_point(layout.hex_to_point(coord))
        expected = color if color is not None else BLACK
        assert surface.get_at((round(center.x), round(center.y)))[:3] == expected


@pytest.mark.parametrize("orientation", list(HexOrientation))
def test_every_edge_is_outlined(orientation: HexOrientation) -> None:
    layout = HexLayout(orientation, Vec2(1.0, 1.0))
    hexes = get_hexes_in_radius(HexCoord(0, 0), 2)
    camera = make_large_camera()
    surface = pygame.Surface((LARGE_SIZE, LARGE_SIZE))
    grid = HexGridDrawComponent(TransformComponent(), layout, [(coord, RED) for coord in hexes],
                                outline_color=BLUE, outline_width=3)

    grid.draw(surface, camera.world_to_screen)

    for coord in hexes:
        corners = layout.get_corners(coord)
        for index, corner in enumerate(corners):
            middle = (corner + corners[(index + 1) % 6]) / 2.0
            assert has_color_near(surface, camera.world_to_screen.transform_point(middle), BLUE)


def test_translucent_outlines_blend_evenly_with_what_is_under_them() -> None:
    """
    Half-opaque blue over red, and over the black background of the unfilled
    hex, including where the lines of neighboring hexes overlap. Everything else
    must be left alone.
    """
    surface = pygame.Surface((LARGE_SIZE, LARGE_SIZE))
    tiles = [(coord, RED) for coord in get_hexes_in_radius(HexCoord(0, 0), 1)]
    grid = HexGridDrawComponent(TransformComponent(), UNIT_LAYOUT, [*tiles, (HexCoord(2, 0), None)],
                                outline_color=BLUE, outline_width=3, outline_opacity=0.5)

    grid.draw(surface, make_large_camera().world_to_screen)

    pixels = pygame.image.tobytes(surface, "RGB")
    colors = {tuple(pixels[index:index + 3]) for index in range(0, len(pixels), 3)}
    expected = [BLACK, RED, (127, 0, 128), (0, 0, 128)]
    for color in colors:
        assert any(max(abs(a - b) for a, b in zip(color, other)) <= 2 for other in expected), color
    for other in expected:
        assert any(max(abs(a - b) for a, b in zip(color, other)) <= 2 for color in colors), other


@pytest.mark.parametrize("opacity", [-0.1, 1.1])
def test_rejects_opacity_out_of_range(opacity: float) -> None:
    with pytest.raises(ValueError):
        HexGridDrawComponent(TransformComponent(), UNIT_LAYOUT, [], outline_opacity=opacity)


def test_no_gaps_between_filled_hexes() -> None:
    """Every pixel of a grid larger than the surface is filled."""
    surface = pygame.Surface((SIZE, SIZE))
    colors = [RED, BLUE]
    grid = make_grid([(coord, colors[index % 2])
                      for index, coord in enumerate(get_hexes_in_radius(HexCoord(0, 0), 6))])

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert count_pixels(surface, BLACK) == 0


@pytest.mark.parametrize("orientation", list(HexOrientation))
def test_fills_stay_inside_their_hexes(orientation: HexOrientation) -> None:
    """
    A mostly red grid with a blue hex, an unfilled hex, and a missing hex. Every
    pixel must have the color of the hex it is in, so red, which is drawn with
    simplified shapes, must not spill into the gaps or past the grid's edge.
    """
    layout = HexLayout(orientation, Vec2(1.0, 1.0))
    colors = {coord: RED for coord in get_hexes_in_radius(HexCoord(0, 0), 3)}
    colors[HexCoord(1, 0)] = BLUE
    colors[HexCoord(-1, 0)] = None
    del colors[HexCoord(0, 2)]
    camera = make_large_camera()
    surface = pygame.Surface((LARGE_SIZE, LARGE_SIZE))

    HexGridDrawComponent(TransformComponent(), layout, colors.items()).draw(
        surface, camera.world_to_screen)

    for x in range(0, LARGE_SIZE, 3):
        for y in range(0, LARGE_SIZE, 3):
            # Skip pixels near an edge, where rounding decides which hex wins
            nearby_hexes = {
                layout.point_to_hex(camera.screen_to_world.transform_point(Vec2(x + dx, y + dy)))
                for dx in (-2.0, 2.0) for dy in (-2.0, 2.0)}
            if len(nearby_hexes) == 1:
                expected = colors.get(nearby_hexes.pop()) or BLACK
                assert surface.get_at((x, y))[:3] == expected


def test_repeated_hex_uses_the_last_color() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED), (HexCoord(0, 0), BLUE)])

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == BLUE


# --- Skipping hexes outside the area being drawn ---

def test_only_chunks_in_the_clip_area_are_visible() -> None:
    """
    At 20 pixels per unit, the surface spans 2.5 units either side of center.
    Rows are 1.5 units apart and each is 2 units tall, so only rows -2 through
    2 reach it. Only rows -2 and -1 reach its top 20 pixels.
    """
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, row), RED) for row in range(-10, 11)])
    view = make_world_to_screen().world_to_screen

    assert len(grid._get_visible(grid._chunks, surface.get_clip(), view)) == 5
    surface.set_clip((0, 0, SIZE, 20))
    assert len(grid._get_visible(grid._chunks, surface.get_clip(), view)) == 2


def test_line_of_hexes_reaching_the_screen_from_outside_is_drawn() -> None:
    """The first hex is far off screen to the left."""
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(q, 0), RED) for q in range(-50, 1)])

    grid.draw(surface, make_world_to_screen().world_to_screen)

    assert surface.get_at((SIZE // 2, SIZE // 2))[:3] == RED


def test_grid_scaled_to_nothing_draws_nothing() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    grid = make_grid([(HexCoord(0, 0), RED)], outline_color=BLUE)
    grid.draw(surface, Affine2D.from_scale(Vec2(0.0, 1.0)))
    assert count_pixels(surface, BLACK) == SIZE * SIZE


# --- Marking changes ---

def test_set_tiles_changes_the_appearance() -> None:
    grid = make_grid([(HexCoord(0, 0), RED)])
    before = grid.appearance
    grid.set_tiles([(HexCoord(0, 0), BLUE)])
    assert grid.appearance != before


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
