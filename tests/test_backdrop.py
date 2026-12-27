"""Tests that the backdrop reuses its image without changing what is drawn."""

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.systems.backdrop import Backdrop

SIZE = (160, 120)
BACKGROUND = (10, 20, 30)
OUTLINE = (64, 64, 64)
COLORS = [(233, 233, 233), (233, 233, 233), (160, 215, 107), None, (102, 153, 204)]


class RecordingDrawable(DrawComponent):
    """Static drawable that records the size and origin of each area it draws."""

    def __init__(self) -> None:
        super().__init__(TransformComponent(), is_static=True)
        self.sizes: list[tuple[int, int]] = []
        self.origins: list[Vec2] = []

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        self.sizes.append(surface.get_clip().size)
        self.origins.append(Vec2(local_to_screen.tx, local_to_screen.ty))

    def get_areas(self, view: Affine2D) -> list[tuple[float, float, int, int]]:
        """
        Get each area drawn, as (left, top, width, height) on the screen. The
        backdrop draws an area by moving its top left corner to the origin.
        """
        return [(view.tx - origin.x, view.ty - origin.y, *size)
                for origin, size in zip(self.origins, self.sizes)]

    def change(self) -> None:
        self._mark_changed()


def make_grid(orientation: HexOrientation = HexOrientation.POINTY,
              rotation: float = 0.0) -> HexGridDrawComponent:
    """Create a static grid larger than the surface, with several colors."""
    tiles = [(coord, COLORS[index % len(COLORS)])
             for index, coord in enumerate(get_hexes_in_radius(HexCoord(0, 0), 20))]
    return HexGridDrawComponent(TransformComponent(Vec2(0.3, -0.7), rotation),
                                HexLayout(orientation, Vec2(1.0, 1.0)), tiles,
                                outline_color=OUTLINE, is_static=True)


def make_camera() -> CameraComponent:
    return CameraComponent(zoom=9.3, viewport_size=Vec2(*SIZE))


def draw(backdrop: Backdrop, drawable: DrawComponent, view: Affine2D) -> bytes:
    """Draw a backdrop and return its pixels."""
    surface = pygame.Surface(SIZE)
    backdrop.draw(surface, [drawable], view, BACKGROUND)
    return pygame.image.tobytes(surface, "RGB")


# --- The image matches a full redraw ---

@pytest.mark.parametrize("orientation", list(HexOrientation))
@pytest.mark.parametrize("rotation", [0.0, 0.4])
def test_panning_draws_the_same_pixels_as_a_full_redraw(orientation: HexOrientation,
                                                        rotation: float) -> None:
    grid = make_grid(orientation, rotation)
    camera = make_camera()
    backdrop = Backdrop()

    # Every direction, small and large steps, and steps smaller than a pixel
    steps = [Vec2(0.4, 0.0), Vec2(0.0, 0.7), Vec2(-1.1, -0.3), Vec2(2.5, 3.1), Vec2(-4.0, 1.0),
             Vec2(0.01, 0.02), Vec2(0.9, -5.2), Vec2(-0.3, 0.2)]
    for step in steps * 3:
        camera.position += step
        view = camera.world_to_screen.snap_translation()
        assert draw(backdrop, grid, view) == draw(Backdrop(), grid, view)


@pytest.mark.parametrize("change", ["zoom", "rotation"])
def test_zooming_and_rotating_draw_the_same_pixels_as_a_full_redraw(change: str) -> None:
    grid = make_grid()
    camera = make_camera()
    backdrop = Backdrop()
    draw(backdrop, grid, camera.world_to_screen.snap_translation())

    setattr(camera, change, getattr(camera, change) + 0.5)
    view = camera.world_to_screen.snap_translation()

    assert draw(backdrop, grid, view) == draw(Backdrop(), grid, view)


def test_replacing_hexes_redraws_the_image() -> None:
    grid = make_grid()
    view = make_camera().world_to_screen.snap_translation()
    backdrop = Backdrop()
    before = draw(backdrop, grid, view)

    grid.set_tiles([(HexCoord(0, 0), (255, 0, 0))])

    after = draw(backdrop, grid, view)
    assert after != before
    assert after == draw(Backdrop(), grid, view)


# --- What is redrawn ---

class TestRedrawnAreas:
    @pytest.fixture
    def drawable(self) -> RecordingDrawable:
        return RecordingDrawable()

    @pytest.fixture
    def backdrop(self, drawable: RecordingDrawable) -> Backdrop:
        """A backdrop that has drawn one frame with an unmoved view."""
        backdrop = Backdrop()
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == [SIZE]
        drawable.sizes.clear()
        drawable.origins.clear()
        return backdrop

    def test_nothing_when_nothing_changed(self, backdrop: Backdrop,
                                          drawable: RecordingDrawable) -> None:
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == []

    @pytest.mark.parametrize("offset, areas", [
        (Vec2(5.0, 0.0), [(0, 0, 5, 120)]),
        (Vec2(-5.0, 0.0), [(155, 0, 5, 120)]),
        (Vec2(0.0, 7.0), [(0, 0, 160, 7)]),
        (Vec2(0.0, -7.0), [(0, 113, 160, 7)]),
        (Vec2(5.0, 7.0), [(0, 0, 5, 120), (5, 0, 155, 7)]),
        (Vec2(-5.0, -7.0), [(155, 0, 5, 120), (0, 113, 155, 7)]),
    ])
    def test_only_uncovered_bands_when_panning(self, backdrop: Backdrop,
                                               drawable: RecordingDrawable, offset: Vec2,
                                               areas: list[tuple[int, int, int, int]]) -> None:
        view = Affine2D.from_translation(offset)
        draw(backdrop, drawable, view)
        assert drawable.get_areas(view) == areas

    @pytest.mark.parametrize("view", [
        Affine2D(a=2.0, d=2.0),
        Affine2D.from_rotation(0.1),
        Affine2D.from_translation(Vec2(160.0, 0.0)),
        Affine2D.from_translation(Vec2(0.0, -500.0)),
        Affine2D.from_translation(Vec2(0.5, 0.0)),
    ])
    def test_everything_when_the_image_cannot_slide(self, backdrop: Backdrop,
                                                    drawable: RecordingDrawable,
                                                    view: Affine2D) -> None:
        draw(backdrop, drawable, view)
        assert drawable.sizes == [SIZE]

    def test_everything_when_marked_changed(self, backdrop: Backdrop,
                                            drawable: RecordingDrawable) -> None:
        drawable.change()
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == [SIZE]

    def test_everything_when_the_owner_moves(self, backdrop: Backdrop,
                                             drawable: RecordingDrawable) -> None:
        drawable._transform.position = Vec2(1.0, 0.0)
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == [SIZE]

    def test_everything_when_the_drawables_change(self, backdrop: Backdrop,
                                                  drawable: RecordingDrawable) -> None:
        surface = pygame.Surface(SIZE)
        backdrop.draw(surface, [drawable, RecordingDrawable()], Affine2D.identity(), BACKGROUND)
        assert drawable.sizes == [SIZE]

    def test_everything_when_the_background_color_changes(self, backdrop: Backdrop,
                                                          drawable: RecordingDrawable) -> None:
        surface = pygame.Surface(SIZE)
        backdrop.draw(surface, [drawable], Affine2D.identity(), (255, 0, 0))
        assert drawable.sizes == [SIZE]
        assert surface.get_at((50, 50))[:3] == (255, 0, 0)

    def test_everything_when_the_surface_size_changes(self, backdrop: Backdrop,
                                                      drawable: RecordingDrawable) -> None:
        backdrop.draw(pygame.Surface((50, 40)), [drawable], Affine2D.identity(), BACKGROUND)
        assert drawable.sizes == [(50, 40)]

    def test_hidden_drawable_disappears(self, backdrop: Backdrop) -> None:
        grid = make_grid()
        view = make_camera().world_to_screen.snap_translation()
        draw(backdrop, grid, view)
        grid.visible = False
        assert set(draw(backdrop, grid, view)) == set(BACKGROUND)
