"""Tests for repeating textures, and for hexes filled with them."""

import math
from pathlib import Path

import pygame
import pytest

from beatclicker.engine.asset_folders import AssetFolders
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius
from beatclicker.engine.hexmap import load_hexmap
from beatclicker.engine.hexmap.paints import load_tile_paints
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.repeating_texture import MAX_BLOCK_SIZE, RepeatingTexture
from beatclicker.engine.systems.backdrop import Backdrop
from tests.hexmap_helpers import make_file

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

SIZE = (240, 180)


def make_quadrant_image(size: int = 64) -> pygame.Surface:
    """An image with a color in each corner: red, green / blue, white."""
    image = pygame.Surface((size, size), 0, 32)
    half = size // 2
    image.fill(RED, (0, 0, half, half))
    image.fill(GREEN, (half, 0, half, half))
    image.fill(BLUE, (0, half, half, half))
    image.fill(WHITE, (half, half, half, half))
    return image


def make_detailed_image() -> pygame.Surface:
    """An image whose pixels all differ, so that any misplaced pixel is noticed."""
    image = pygame.Surface((64, 48), 0, 32)
    for x in range(64):
        for y in range(48):
            image.set_at((x, y), (x * 4, y * 5, (x * 7 + y * 13) % 256))
    return image


def is_near_color(actual: tuple[int, ...], expected: tuple[int, int, int]) -> bool:
    """Compare colors, allowing for rounding when an image is scaled."""
    return all(abs(first - second) <= 4 for first, second in zip(actual, expected))


def make_view(zoom: float, x: float = 0.0, y: float = 0.0) -> Affine2D:
    """A view with y up, as the camera makes, and the origin at a pixel."""
    return Affine2D(a=zoom, d=-zoom, tx=x, ty=y)


# --- RepeatingTexture ---

class TestRepeatingTexture:
    def test_height_follows_the_images_proportions(self) -> None:
        texture = RepeatingTexture(pygame.Surface((200, 50), 0, 32), 8.0)
        assert texture.height == 2.0

    @pytest.mark.parametrize("width", [0.0, -1.0])
    def test_rejects_non_positive_width(self, width: float) -> None:
        with pytest.raises(ValueError):
            RepeatingTexture(make_quadrant_image(), width)

    def test_top_left_corner_is_at_the_origin_and_repeats(self) -> None:
        """At 10 pixels per unit, a copy 4 units wide is 40 pixels wide."""
        surface = pygame.Surface(SIZE)
        RepeatingTexture(make_quadrant_image(), 4.0).cover(surface, make_view(10.0, 50.0, 30.0))
        for copy_x in (10, 50, 90, 210):
            for copy_y in (-10, 30, 70, 150):
                for dx, dy, color in [(10, 10, RED), (30, 10, GREEN),
                                      (10, 30, BLUE), (30, 30, WHITE)]:
                    point = (copy_x + dx, copy_y + dy)
                    if surface.get_rect().collidepoint(point):
                        assert is_near_color(surface.get_at(point), color), point

    @pytest.mark.parametrize("zoom", [7.09, 7.13, 7.17, 7.21])
    def test_far_copies_are_not_out_of_place(self, zoom: float) -> None:
        """
        Copies are 4 units wide, which is never a whole number of pixels here.
        Finds the start of the 20th copy, where the image goes from white and
        green to red and blue. Rounding each copy's size would put it up to 10
        pixels out of place.
        """
        surface = pygame.Surface((800, 40))
        RepeatingTexture(make_quadrant_image(), 4.0).cover(surface, make_view(zoom))
        exact = 20 * 4.0 * zoom
        green = [surface.get_at((x, 4))[1] for x in range(800)]
        before, after = math.floor(exact) - 2, math.floor(exact) + 2
        assert green[before] > 200
        assert green[after] < 50

    @pytest.mark.parametrize("zoom", [3.0, 17.3, 200.0])
    def test_covers_the_whole_clip_area_and_nothing_else(self, zoom: float) -> None:
        """200 pixels per unit makes a copy several blocks wide."""
        image = pygame.Surface((32, 32), 0, 32)
        image.fill(RED)
        texture = RepeatingTexture(image, 5.0)
        assert 5.0 * 200.0 > 2 * MAX_BLOCK_SIZE
        surface = pygame.Surface(SIZE)
        clip = pygame.Rect(20, 30, 150, 100)
        surface.set_clip(clip)

        texture.cover(surface, make_view(zoom, 33.0, -470.0))

        for x in range(SIZE[0]):
            for y in range(SIZE[1]):
                expected = RED if clip.collidepoint(x, y) else BLACK
                assert is_near_color(surface.get_at((x, y)), expected), (x, y)

    @pytest.mark.parametrize("zoom", [10.0, 200.0])
    def test_moving_by_whole_pixels_moves_every_pixel(self, zoom: float) -> None:
        texture = RepeatingTexture(make_detailed_image(), 5.0)
        before = pygame.Surface(SIZE)
        after = pygame.Surface(SIZE)
        texture.cover(before, make_view(zoom, 10.4, 20.8))
        texture.cover(after, make_view(zoom, 10.4 + 13.0, 20.8 - 6.0))
        for x in range(13, SIZE[0]):
            for y in range(SIZE[1] - 6):
                assert after.get_at((x, y)) == before.get_at((x - 13, y + 6))

    def test_scales_again_when_the_zoom_changes(self) -> None:
        texture = RepeatingTexture(make_quadrant_image(), 4.0)
        texture.cover(pygame.Surface(SIZE), make_view(10.0))
        used = pygame.Surface(SIZE)
        new = pygame.Surface(SIZE)
        texture.cover(used, make_view(25.0))
        RepeatingTexture(make_quadrant_image(), 4.0).cover(new, make_view(25.0))
        assert pygame.image.tobytes(used, "RGB") == pygame.image.tobytes(new, "RGB")


# --- Hexes filled with textures ---

def draw_grid(grid: HexGridDrawComponent, camera: CameraComponent) -> pygame.Surface:
    surface = pygame.Surface(SIZE)
    grid.draw(surface, camera.world_to_screen)
    return surface


@pytest.mark.parametrize("orientation", list(HexOrientation))
@pytest.mark.parametrize("texture_is_most_common", [True, False])
def test_texture_fills_only_its_own_hexes(orientation: HexOrientation,
                                          texture_is_most_common: bool) -> None:
    """
    Alternates a texture with a color, an unfilled hex, and a missing hex. Every
    pixel in a textured hex must match the texture laid over the whole surface.
    """
    layout = HexLayout(orientation, Vec2(1.0, 1.0))
    texture = RepeatingTexture(make_detailed_image(), 3.0)
    paints = {coord: texture if texture_is_most_common else RED
              for coord in get_hexes_in_radius(HexCoord(0, 0), 2)}
    paints[HexCoord(1, 0)] = RED if texture_is_most_common else texture
    paints[HexCoord(-1, 0)] = None
    del paints[HexCoord(0, 1)]
    camera = CameraComponent(position=Vec2(0.3, -0.2), zoom=19.0, viewport_size=Vec2(*SIZE))

    surface = draw_grid(HexGridDrawComponent(TransformComponent(), layout, paints.items()), camera)
    whole_texture = pygame.Surface(SIZE)
    texture.cover(whole_texture, camera.world_to_screen)

    for x in range(SIZE[0]):
        for y in range(SIZE[1]):
            # Skip pixels near an edge, where rounding decides which hex wins
            nearby_hexes = {
                layout.point_to_hex(camera.screen_to_world.transform_point(Vec2(x + dx, y + dy)))
                for dx in (-2.0, 2.0) for dy in (-2.0, 2.0)}
            if len(nearby_hexes) > 1:
                continue
            paint = paints.get(nearby_hexes.pop())
            if paint is texture:
                assert surface.get_at((x, y)) == whole_texture.get_at((x, y)), (x, y)
            else:
                assert surface.get_at((x, y))[:3] == (paint or BLACK), (x, y)


@pytest.mark.parametrize("orientation", list(HexOrientation))
@pytest.mark.parametrize("zoom", [8.3, 61.7])
def test_no_gaps_between_textured_hexes(orientation: HexOrientation, zoom: float) -> None:
    image = pygame.Surface((32, 32), 0, 32)
    image.fill(GREEN)
    textures = [RepeatingTexture(image, 3.0), RepeatingTexture(image, 4.0)]
    tiles = [(coord, textures[index % 2])
             for index, coord in enumerate(get_hexes_in_radius(HexCoord(0, 0), 14))]
    camera = CameraComponent(zoom=zoom, viewport_size=Vec2(*SIZE))
    surface = draw_grid(HexGridDrawComponent(TransformComponent(),
                                             HexLayout(orientation, Vec2(1.0, 1.0)), tiles), camera)
    # A gap would show the black surface, which has no green
    assert min(pygame.image.tobytes(surface, "RGB")[1::3]) >= 250


@pytest.mark.parametrize("orientation", list(HexOrientation))
def test_textured_hex_can_cross_any_part_of_the_clip_area(orientation: HexOrientation) -> None:
    """
    Places a hex 24 pixels across at every point in and around a small clip
    area, so that it touches each edge and corner by every amount.
    """
    layout = HexLayout(orientation, Vec2(1.0, 1.0))
    grid = HexGridDrawComponent(TransformComponent(), layout, [
        (HexCoord(0, 0), RepeatingTexture(make_quadrant_image(), 1.0))])
    surface = pygame.Surface((60, 60))
    surface.set_clip((20, 20, 15, 15))
    for x in range(60):
        for y in range(60):
            grid.draw(surface, make_view(12.0, float(x), float(y)))


def test_panning_a_textured_grid_matches_a_full_redraw() -> None:
    texture = RepeatingTexture(make_detailed_image(), 7.0)
    tiles = [(coord, RED if index % 9 == 0 else texture)
             for index, coord in enumerate(get_hexes_in_radius(HexCoord(0, 0), 20))]
    grid = HexGridDrawComponent(TransformComponent(Vec2(0.3, -0.7)),
                                HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0)), tiles,
                                outline_color=WHITE, outline_opacity=0.4, is_static=True)
    camera = CameraComponent(zoom=9.3, viewport_size=Vec2(*SIZE))
    backdrop = Backdrop()
    for step in [Vec2(0.4, 0.0), Vec2(-1.1, -0.3), Vec2(2.5, 3.1), Vec2(-4.0, 1.0)] * 3:
        camera.position += step
        view = camera.world_to_screen.snap_translation()
        slid, redrawn = pygame.Surface(SIZE), pygame.Surface(SIZE)
        backdrop.draw(slid, [grid], view, BLACK)
        Backdrop().draw(redrawn, [grid], view, BLACK)
        assert pygame.image.tobytes(slid, "RGB") == pygame.image.tobytes(redrawn, "RGB")


# --- Paints from a map file ---

class TestTilePaints:
    LAYOUT = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))

    @pytest.fixture
    def assets(self, tmp_path: Path) -> AssetFolders:
        """Asset folders holding textures/stars.png, which is 64 pixels square."""
        (tmp_path / "textures").mkdir()
        pygame.image.save(make_quadrant_image(), str(tmp_path / "textures" / "stars.png"))
        assets = AssetFolders()
        assets.add_folder(tmp_path)
        return assets

    def load_paint(self, assets: AssetFolders, *properties: str) -> object:
        """Load a map with one tile that has the given properties, and get its paint."""
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M", "stamp M map", "  size 1 1", "  tiles", "    s", "  end", "end",
            "tile s space", *[f"  property {entry}" for entry in properties], "end"))
        return load_tile_paints(hexmap, assets, self.LAYOUT)["s"]

    def test_image_with_a_width_is_a_texture(self, assets: AssetFolders) -> None:
        """A pointy-top hex of size 1 is sqrt(3) wide."""
        paint = self.load_paint(assets, "color=#FF0000", "image=textures/stars.png",
                                "image_width=20")
        assert isinstance(paint, RepeatingTexture)
        assert paint.width == pytest.approx(20.0 * 3.0 ** 0.5)

    def test_color_alone(self, assets: AssetFolders) -> None:
        assert self.load_paint(assets, "color=#FF0000") == RED

    def test_image_without_a_width_uses_the_color(self, assets: AssetFolders) -> None:
        assert self.load_paint(assets, "color=#FF0000", "image=textures/stars.png") == RED

    def test_no_color_or_image_is_not_filled(self, assets: AssetFolders) -> None:
        assert self.load_paint(assets) is None

    def test_missing_image(self, assets: AssetFolders) -> None:
        with pytest.raises(FileNotFoundError):
            self.load_paint(assets, "image=textures/missing.png", "image_width=20")

    def test_invalid_width(self, assets: AssetFolders) -> None:
        with pytest.raises(ValueError):
            self.load_paint(assets, "image=textures/stars.png", "image_width=wide")
