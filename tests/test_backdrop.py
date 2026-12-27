"""Tests that the backdrop reuses its image without changing what is drawn."""

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.systems.backdrop import SLICE_COUNT, Backdrop

SIZE = (160, 120)

# The kept image extends 5% past each side: 8 pixels left and right, and 6
# above and below
IMAGE_SIZE = (176, 132)

# While zooming, a new image is drawn in this many slices, one each frame
SLICE_SIZE = (176, 22)
assert SLICE_COUNT == 6
BACKGROUND = (10, 20, 30)
OUTLINE = (64, 64, 64)
COLORS = [(233, 233, 233), (233, 233, 233), (160, 215, 107), None, (102, 153, 204)]


class RecordingDrawable(DrawComponent):
    """Static drawable that records each area it draws."""

    def __init__(self) -> None:
        super().__init__(TransformComponent(), is_static=True)
        self.draws: list[tuple[pygame.Rect, Affine2D]] = []

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        self.draws.append((surface.get_clip(), local_to_screen))

    @property
    def sizes(self) -> list[tuple[int, int]]:
        """The size of each area drawn."""
        return [area.size for area, _ in self.draws]

    def get_areas(self, view: Affine2D) -> list[tuple[float, float, int, int]]:
        """
        Get each area drawn, as (left, top, width, height) on the screen. The
        backdrop draws onto its own surface, where the view is shifted.
        """
        return [(area.left - drawn_view.tx + view.tx, area.top - drawn_view.ty + view.ty,
                 *area.size) for area, drawn_view in self.draws]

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


def test_rotating_draws_the_same_pixels_as_a_full_redraw() -> None:
    grid = make_grid()
    camera = make_camera()
    backdrop = Backdrop()
    draw(backdrop, grid, camera.world_to_screen.snap_translation())

    camera.rotation = 0.5
    view = camera.world_to_screen.snap_translation()

    assert draw(backdrop, grid, view) == draw(Backdrop(), grid, view)


@pytest.mark.parametrize("zoom_step", [1.03, 1.0 / 1.2])
@pytest.mark.parametrize("pan_step", [Vec2(0.0, 0.0), Vec2(0.7, -0.4)])
def test_image_is_exact_again_after_zooming_stops(zoom_step: float, pan_step: Vec2) -> None:
    """Includes panning while the new image is still being drawn."""
    grid = make_grid()
    camera = make_camera()
    backdrop = Backdrop()
    for _ in range(5):
        camera.zoom *= zoom_step
        draw(backdrop, grid, camera.world_to_screen.snap_translation())

    for _ in range(SLICE_COUNT):
        camera.position += pan_step
        view = camera.world_to_screen.snap_translation()
        final_frame = draw(backdrop, grid, view)
    assert final_frame == draw(Backdrop(), grid, view)


@pytest.mark.parametrize("zoom_step", [1.02, 1.0 / 1.02])
@pytest.mark.parametrize("pan_step", [Vec2(0.0, 0.0), Vec2(0.5, -0.3)])
def test_hexes_are_in_the_right_place_while_zooming(zoom_step: float, pan_step: Vec2) -> None:
    """
    Checks the center of every hex on screen, on every frame, whether it comes
    from the current image or, when zooming out, from the wide one.
    """
    layout = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))
    palette = [(200, 0, 0), (0, 200, 0), (0, 0, 200)]
    tiles = [(coord, palette[(coord.q - coord.r) % 3])
             for coord in get_hexes_in_radius(HexCoord(0, 0), 20)]
    grid = HexGridDrawComponent(TransformComponent(), layout, tiles, is_static=True)
    camera = CameraComponent(zoom=4.0, viewport_size=Vec2(*SIZE))
    backdrop = Backdrop()

    # Start wide, then zoom in and wait for a sharp image
    draw(backdrop, grid, camera.world_to_screen.snap_translation())
    camera.zoom = 14.0
    for _ in range(SLICE_COUNT + 1):
        draw(backdrop, grid, camera.world_to_screen.snap_translation())

    for _ in range(20):
        view = camera.world_to_screen.snap_translation()
        surface = pygame.Surface(SIZE)
        backdrop.draw(surface, [grid], view, BACKGROUND)
        for coord, color in tiles:
            center = view.transform_point(layout.hex_to_point(coord))
            point = (round(center.x), round(center.y))
            if surface.get_rect().collidepoint(point):
                actual = surface.get_at(point)[:3]
                assert max(abs(a - b) for a, b in zip(actual, color)) < 30, (coord, camera.zoom)
        camera.zoom *= zoom_step
        camera.position += pan_step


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
        assert drawable.sizes == [IMAGE_SIZE]
        drawable.draws.clear()
        return backdrop

    def test_nothing_when_nothing_changed(self, backdrop: Backdrop,
                                          drawable: RecordingDrawable) -> None:
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == []

    @pytest.mark.parametrize("offset, areas", [
        (Vec2(5.0, 0.0), [(-8, -6, 5, 132)]),
        (Vec2(-5.0, 0.0), [(163, -6, 5, 132)]),
        (Vec2(0.0, 7.0), [(-8, -6, 176, 7)]),
        (Vec2(0.0, -7.0), [(-8, 119, 176, 7)]),
        (Vec2(5.0, 7.0), [(-8, -6, 5, 132), (-3, -6, 171, 7)]),
        (Vec2(-5.0, -7.0), [(163, -6, 5, 132), (-8, 119, 171, 7)]),
    ])
    def test_only_uncovered_bands_when_panning(self, backdrop: Backdrop,
                                               drawable: RecordingDrawable, offset: Vec2,
                                               areas: list[tuple[int, int, int, int]]) -> None:
        view = Affine2D.from_translation(offset)
        draw(backdrop, drawable, view)
        assert drawable.get_areas(view) == areas

    def zoom_to(self, backdrop: Backdrop, drawable: RecordingDrawable,
                zooms: list[float]) -> list[int]:
        """Draw a frame at each zoom, and return how many areas each frame drew."""
        counts = []
        for zoom in zooms:
            drawable.draws.clear()
            draw(backdrop, drawable, Affine2D(a=zoom, d=zoom))
            counts.append(len(drawable.draws))
        return counts

    def test_nothing_until_the_stretch_limit(self, backdrop: Backdrop,
                                             drawable: RecordingDrawable) -> None:
        """Zooms around the center, so the image reaches every edge until the limit."""
        for zoom in [1.03, 1.06, 1.09, 0.97, 0.94, 0.92]:
            draw(backdrop, drawable, Affine2D(a=zoom, d=zoom, tx=SIZE[0] / 2.0 * (1.0 - zoom),
                                              ty=SIZE[1] / 2.0 * (1.0 - zoom)))
        assert drawable.sizes == []

    def test_one_slice_each_frame_past_the_stretch_limit(self, backdrop: Backdrop,
                                                         drawable: RecordingDrawable) -> None:
        """The new image is drawn at the zoom that passed the limit."""
        zooms = [1.12, 1.13, 1.14, 1.15, 1.16, 1.17, 1.18, 1.19]
        assert self.zoom_to(backdrop, drawable, zooms) == [1, 1, 1, 1, 1, 1, 0, 0]

    def test_new_image_when_the_edge_comes_into_view(self, backdrop: Backdrop,
                                                     drawable: RecordingDrawable) -> None:
        """
        Zooms in by less than the limit while moving right by 10 pixels, which
        is more than the 8 the image has to spare.
        """
        draw(backdrop, drawable, Affine2D(a=1.02, d=1.02, tx=5.0))
        assert drawable.sizes == []
        draw(backdrop, drawable, Affine2D(a=1.03, d=1.03, tx=10.0))
        assert drawable.sizes == [SLICE_SIZE]

    def test_background_shows_where_no_image_reaches(self, backdrop: Backdrop,
                                                     drawable: RecordingDrawable) -> None:
        """Zooming out by half around the top left corner leaves half uncovered."""
        surface = pygame.Surface(SIZE)
        surface.fill((255, 0, 0))
        backdrop.draw(surface, [drawable], Affine2D(a=0.5, d=0.5), BACKGROUND)
        assert surface.get_at((SIZE[0] - 1, SIZE[1] - 1))[:3] == BACKGROUND

    def test_slices_cover_the_image(self, backdrop: Backdrop, drawable: RecordingDrawable) -> None:
        for zoom in [1.12, 1.13, 1.14, 1.15, 1.16, 1.17]:
            draw(backdrop, drawable, Affine2D(a=zoom, d=zoom))
        assert drawable.get_areas(Affine2D.identity()) == [
            (-8, top, *SLICE_SIZE) for top in [-6, 16, 38, 60, 82, 104]]

    def test_one_slice_each_frame_when_zooming_stops(self, backdrop: Backdrop,
                                                     drawable: RecordingDrawable) -> None:
        assert self.zoom_to(backdrop, drawable, [1.05] * 9) == [0, 1, 1, 1, 1, 1, 1, 0, 0]

    def test_unfinished_image_is_replaced_when_zooming_stops_elsewhere(
            self, backdrop: Backdrop, drawable: RecordingDrawable) -> None:
        """Two slices are drawn at 1.2, then a whole new image at 1.21."""
        assert self.zoom_to(backdrop, drawable, [1.2, 1.21]) == [1, 1]
        assert self.zoom_to(backdrop, drawable, [1.21] * 7) == [1, 1, 1, 1, 1, 1, 0]

    def test_never_more_than_a_slice_however_fast_the_zoom(self, backdrop: Backdrop,
                                                           drawable: RecordingDrawable) -> None:
        zooms = [1.3 ** step for step in [1, 2, 3, 4, 5, 4, 3, 2, 1, 0, -1, -2, 0, 2, 4, 1, -2, 3]]
        assert max(self.zoom_to(backdrop, drawable, zooms)) == 1
        assert set(drawable.sizes) <= {SLICE_SIZE}

    def test_everything_when_a_drawable_changes_while_zooming(self, backdrop: Backdrop,
                                                              drawable: RecordingDrawable) -> None:
        drawable.change()
        draw(backdrop, drawable, Affine2D(a=1.05, d=1.05))
        assert drawable.sizes == [IMAGE_SIZE]

    @pytest.mark.parametrize("view", [
        Affine2D(a=1.05, d=1.0),
        Affine2D.from_rotation(0.1),
        Affine2D.from_translation(Vec2(176.0, 0.0)),
        Affine2D.from_translation(Vec2(0.0, -500.0)),
        Affine2D.from_translation(Vec2(0.5, 0.0)),
    ])
    def test_everything_when_the_image_cannot_slide(self, backdrop: Backdrop,
                                                    drawable: RecordingDrawable,
                                                    view: Affine2D) -> None:
        draw(backdrop, drawable, view)
        assert drawable.sizes == [IMAGE_SIZE]

    def test_everything_when_marked_changed(self, backdrop: Backdrop,
                                            drawable: RecordingDrawable) -> None:
        drawable.change()
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == [IMAGE_SIZE]

    def test_everything_when_the_owner_moves(self, backdrop: Backdrop,
                                             drawable: RecordingDrawable) -> None:
        drawable._transform.position = Vec2(1.0, 0.0)
        draw(backdrop, drawable, Affine2D.identity())
        assert drawable.sizes == [IMAGE_SIZE]

    def test_everything_when_the_drawables_change(self, backdrop: Backdrop,
                                                  drawable: RecordingDrawable) -> None:
        surface = pygame.Surface(SIZE)
        backdrop.draw(surface, [drawable, RecordingDrawable()], Affine2D.identity(), BACKGROUND)
        assert drawable.sizes == [IMAGE_SIZE]

    def test_everything_when_the_background_color_changes(self, backdrop: Backdrop,
                                                          drawable: RecordingDrawable) -> None:
        surface = pygame.Surface(SIZE)
        backdrop.draw(surface, [drawable], Affine2D.identity(), (255, 0, 0))
        assert drawable.sizes == [IMAGE_SIZE]
        assert surface.get_at((50, 50))[:3] == (255, 0, 0)

    def test_everything_when_the_surface_size_changes(self, backdrop: Backdrop,
                                                      drawable: RecordingDrawable) -> None:
        backdrop.draw(pygame.Surface((50, 40)), [drawable], Affine2D.identity(), BACKGROUND)
        assert drawable.sizes == [(56, 44)]

    def test_hidden_drawable_disappears(self, backdrop: Backdrop) -> None:
        grid = make_grid()
        view = make_camera().world_to_screen.snap_translation()
        draw(backdrop, grid, view)
        grid.visible = False
        assert set(draw(backdrop, grid, view)) == set(BACKGROUND)
