"""Tests for CameraComponent and CameraEntity."""

import math

import pytest

from beatclicker.engine.camera_entity import CameraEntity
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.object_state import ObjectState

VIEWPORT = Vec2(800.0, 600.0)
CENTER = Vec2(400.0, 300.0)
ZOOM = 20.0


def make_camera(position: Vec2 = Vec2(), rotation: float = 0.0) -> CameraComponent:
    """Create a camera with the standard test viewport and zoom."""
    return CameraComponent(position=position, rotation=rotation, zoom=ZOOM,
                           viewport_size=VIEWPORT)


def assert_points_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two points are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


def assert_transforms_close(actual: Affine2D, expected: Affine2D) -> None:
    """Assert that two transforms have approximately equal components."""
    assert (actual.a, actual.b, actual.c, actual.d, actual.tx, actual.ty) == pytest.approx(
        (expected.a, expected.b, expected.c, expected.d, expected.tx, expected.ty))


# --- World to screen ---

class TestWorldToScreen:
    def test_camera_position_is_at_viewport_center(self) -> None:
        camera = make_camera(position=Vec2(5.0, -3.0))
        assert_points_close(camera.world_to_screen.transform_point(Vec2(5.0, -3.0)), CENTER)

    def test_zoom_is_pixels_per_world_unit(self) -> None:
        camera = make_camera()
        assert_points_close(camera.world_to_screen.transform_point(Vec2(1.0, 0.0)),
                            CENTER + Vec2(ZOOM, 0.0))

    def test_higher_world_point_is_higher_on_screen(self) -> None:
        """World y is up and screen y counts pixels downward."""
        camera = make_camera()
        assert_points_close(camera.world_to_screen.transform_point(Vec2(0.0, 1.0)),
                            CENTER - Vec2(0.0, ZOOM))

    def test_counterclockwise_camera_turns_world_clockwise(self) -> None:
        """Turning the camera a quarter turn left brings world up to screen right."""
        camera = make_camera(rotation=math.pi / 2.0)
        assert_points_close(camera.world_to_screen.transform_point(Vec2(0.0, 1.0)),
                            CENTER + Vec2(ZOOM, 0.0))

    def test_camera_scale_widens_the_view(self) -> None:
        """A camera scaled by 2 shows twice as much of the world."""
        camera = make_camera()
        camera.scale = Vec2(2.0, 2.0)
        assert_points_close(camera.world_to_screen.transform_point(Vec2(2.0, 0.0)),
                            CENTER + Vec2(ZOOM, 0.0))


# --- Screen to world ---

class TestScreenToWorld:
    def test_viewport_center_is_camera_position(self) -> None:
        camera = make_camera(position=Vec2(5.0, -3.0))
        assert_points_close(camera.screen_to_world.transform_point(CENTER), Vec2(5.0, -3.0))

    def test_round_trip(self) -> None:
        camera = make_camera(position=Vec2(12.0, 7.5), rotation=0.6)
        for point in [Vec2(0.0, 0.0), Vec2(3.0, -4.0), Vec2(-10.0, 2.5)]:
            screen = camera.world_to_screen.transform_point(point)
            assert_points_close(camera.screen_to_world.transform_point(screen), point)


# --- View ---

class TestView:
    def test_view_is_inverse_of_placement(self) -> None:
        camera = make_camera(position=Vec2(4.0, 1.0), rotation=1.1)
        assert_transforms_close(camera.view @ camera.local_to_world, Affine2D.identity())


# --- Changes ---

class TestChanges:
    def test_matrices_follow_changes_without_update(self) -> None:
        camera = make_camera()

        camera.position = Vec2(1.0, 0.0)
        assert_points_close(camera.world_to_screen.transform_point(Vec2(1.0, 0.0)), CENTER)

        camera.zoom = 10.0
        assert_points_close(camera.world_to_screen.transform_point(Vec2(2.0, 0.0)),
                            CENTER + Vec2(10.0, 0.0))

        camera.viewport_size = Vec2(200.0, 100.0)
        assert_points_close(camera.world_to_screen.transform_point(Vec2(1.0, 0.0)),
                            Vec2(100.0, 50.0))

    @pytest.mark.parametrize("zoom", [0.0, -1.0])
    def test_zoom_must_be_positive(self, zoom: float) -> None:
        with pytest.raises(ValueError):
            CameraComponent(zoom=zoom)
        camera = make_camera()
        with pytest.raises(ValueError):
            camera.zoom = zoom

    @pytest.mark.parametrize("size", [Vec2(0.0, 100.0), Vec2(100.0, -1.0)])
    def test_viewport_must_be_positive(self, size: Vec2) -> None:
        with pytest.raises(ValueError):
            CameraComponent(viewport_size=size)
        camera = make_camera()
        with pytest.raises(ValueError):
            camera.viewport_size = size


# --- CameraEntity ---

class TestCameraEntity:
    def test_creates_camera_as_root_transform(self) -> None:
        entity = CameraEntity()
        assert type(entity.camera_component) is CameraComponent
        assert entity.root_transform is entity.camera_component

    def test_takes_ownership_of_supplied_camera(self) -> None:
        camera = make_camera()
        entity = CameraEntity(camera=camera)
        assert entity.camera_component is camera
        assert entity.root_transform is camera

    def test_camera_follows_entity_lifecycle(self) -> None:
        entity = CameraEntity()
        assert entity.camera_component.state is ObjectState.CREATED
        entity.set_up()
        assert entity.camera_component.state is ObjectState.READY
        entity.tear_down()
        assert entity.camera_component.state is ObjectState.DESTROYED


# --- Fitting ---

class TestFitToBounds:
    def test_centers_on_rectangle(self) -> None:
        camera = make_camera()
        camera.fit_to_bounds(Vec2(0.0, 0.0), Vec2(10.0, 4.0))
        assert camera.position == Vec2(5.0, 2.0)

    def test_zooms_to_tighter_axis(self) -> None:
        """800 / 10 = 80 across and 600 / 4 = 150 down, so 80 fits both."""
        camera = make_camera()
        camera.fit_to_bounds(Vec2(0.0, 0.0), Vec2(10.0, 4.0))
        assert camera.zoom == pytest.approx(80.0)

    def test_rectangle_spans_viewport_on_tighter_axis(self) -> None:
        camera = make_camera()
        camera.fit_to_bounds(Vec2(0.0, 0.0), Vec2(10.0, 4.0))
        assert camera.world_to_screen.transform_point(Vec2(0.0, 2.0)).x == pytest.approx(0.0)
        assert camera.world_to_screen.transform_point(Vec2(10.0, 2.0)).x == pytest.approx(800.0)

    def test_margin_widens_rectangle(self) -> None:
        """With a margin of 1, the rectangle is 12 x 6: 800 / 12 is tighter than 600 / 6."""
        camera = make_camera()
        camera.fit_to_bounds(Vec2(0.0, 0.0), Vec2(10.0, 4.0), margin=1.0)
        assert camera.zoom == pytest.approx(800.0 / 12.0)

    def test_scaled_camera_zooms_in_proportionally(self) -> None:
        camera = make_camera()
        camera.scale = Vec2(2.0, 2.0)
        camera.fit_to_bounds(Vec2(0.0, 0.0), Vec2(10.0, 4.0))
        assert camera.zoom == pytest.approx(160.0)
        assert camera.world_to_screen.transform_point(Vec2(10.0, 2.0)).x == pytest.approx(800.0)

    def test_flat_rectangle_cannot_be_fit(self) -> None:
        camera = make_camera()
        with pytest.raises(ValueError):
            camera.fit_to_bounds(Vec2(0.0, 1.0), Vec2(10.0, 1.0))
