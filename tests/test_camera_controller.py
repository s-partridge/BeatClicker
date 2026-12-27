"""Tests for CameraController."""

from typing import Iterator

import pytest

from beatclicker.engine import engine
from beatclicker.engine.camera_entity import CameraEntity
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.controllers.camera_controller import CameraController
from beatclicker.engine.entity import Entity
from beatclicker.engine.math import Vec2
from beatclicker.engine.systems.input_system import (
    INPUT_ACTION_CHANNEL,
    ActionPhase,
    InputAction,
)

FRAME = 1.0 / 60.0
ZOOM = 10.0


def publish(name: str, phase: ActionPhase, position: Vec2 = Vec2(),
            delta: Vec2 = Vec2()) -> None:
    """Publish an action the way InputSystem does."""
    engine.event_dispatcher.publish(INPUT_ACTION_CHANNEL,
                                    action=InputAction(name, phase, position, delta))


def run_frames(controller: CameraController, count: int) -> None:
    """Update the controller for a number of 60 Hz frames."""
    for _ in range(count):
        controller.update(FRAME)


def assert_points_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two points are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


@pytest.fixture
def camera() -> Iterator[CameraEntity]:
    camera = CameraEntity(camera=CameraComponent(zoom=ZOOM, viewport_size=Vec2(200.0, 100.0)))
    camera.set_up()
    yield camera
    camera.tear_down()


@pytest.fixture
def controller(camera: CameraEntity) -> Iterator[CameraController]:
    controller = CameraController()
    controller.set_up()
    controller.possess(camera)
    yield controller
    controller.tear_down()


# --- Possession ---

class TestPossession:
    def test_only_cameras_can_be_possessed(self) -> None:
        with pytest.raises(TypeError):
            CameraController().possess(Entity())

    def test_release_stops_control(self, controller: CameraController,
                                   camera: CameraEntity) -> None:
        controller.release()
        publish("pan", ActionPhase.PRESSED)
        publish("pan", ActionPhase.MOVED, delta=Vec2(10.0, 0.0))
        assert camera.camera_component.position == Vec2()
        assert controller.motion.transform is None

    def test_disabled_controller_ignores_actions(self, controller: CameraController,
                                                 camera: CameraEntity) -> None:
        controller.enabled = False
        publish("pan", ActionPhase.PRESSED)
        publish("pan", ActionPhase.MOVED, delta=Vec2(10.0, 0.0))
        assert camera.camera_component.position == Vec2()

    def test_zoom_limits_are_checked(self) -> None:
        with pytest.raises(ValueError):
            CameraController(min_zoom=0.0)
        with pytest.raises(ValueError):
            CameraController(min_zoom=5.0, max_zoom=2.0)


# --- Drag panning ---

class TestDrag:
    def test_drag_keeps_the_point_under_the_pointer(self, controller: CameraController,
                                                    camera: CameraEntity) -> None:
        """At zoom 10, dragging 10 pixels moves the view 1 world unit."""
        publish("pan", ActionPhase.PRESSED)
        publish("pan", ActionPhase.MOVED, delta=Vec2(10.0, 0.0))
        assert_points_close(camera.camera_component.position, Vec2(-1.0, 0.0))

        # Dragging down the screen moves the camera up the y-up world
        publish("pan", ActionPhase.MOVED, delta=Vec2(0.0, 10.0))
        assert_points_close(camera.camera_component.position, Vec2(-1.0, 1.0))

    def test_release_coasts_and_comes_to_rest(self, controller: CameraController,
                                              camera: CameraEntity) -> None:
        publish("pan", ActionPhase.PRESSED)
        publish("pan", ActionPhase.MOVED, delta=Vec2(10.0, 0.0))
        controller.update(FRAME)
        publish("pan", ActionPhase.RELEASED)

        released_at = camera.camera_component.position.x
        controller.update(FRAME)
        assert camera.camera_component.position.x < released_at

        run_frames(controller, 120)
        assert controller.motion.velocity == Vec2()

    def test_release_without_movement_does_not_coast(self, controller: CameraController,
                                                     camera: CameraEntity) -> None:
        publish("pan", ActionPhase.PRESSED)
        publish("pan", ActionPhase.RELEASED)
        run_frames(controller, 10)
        assert camera.camera_component.position == Vec2()


# --- Keyboard panning ---

class TestKeyboard:
    def test_held_key_pans_and_release_eases_to_a_stop(self, controller: CameraController,
                                                       camera: CameraEntity) -> None:
        publish("pan_right", ActionPhase.PRESSED)
        run_frames(controller, 30)
        position = camera.camera_component.position
        assert position.x > 0.0
        assert position.y == pytest.approx(0.0)

        publish("pan_right", ActionPhase.RELEASED)
        run_frames(controller, 3)
        assert camera.camera_component.position.x > position.x

        run_frames(controller, 120)
        assert controller.motion.velocity == Vec2()

    def test_pan_up_moves_up_the_world(self, controller: CameraController,
                                       camera: CameraEntity) -> None:
        publish("pan_up", ActionPhase.PRESSED)
        run_frames(controller, 10)
        assert camera.camera_component.position.y > 0.0

    def test_speed_is_in_screen_pixels(self, camera: CameraEntity) -> None:
        """At twice the zoom, the same keys move the camera half as far in the world."""
        distances = []
        for zoom in (ZOOM, ZOOM * 2.0):
            camera.camera_component.position = Vec2()
            camera.camera_component.zoom = zoom
            controller = CameraController()
            controller.set_up()
            controller.possess(camera)
            publish("pan_right", ActionPhase.PRESSED)
            run_frames(controller, 20)
            publish("pan_right", ActionPhase.RELEASED)
            distances.append(camera.camera_component.position.x)
            controller.tear_down()
        assert distances[1] == pytest.approx(distances[0] / 2.0)


# --- Zooming ---

class TestZoom:
    def test_wheel_zooms_in_around_the_pointer(self, controller: CameraController,
                                               camera: CameraEntity) -> None:
        anchor = Vec2(150.0, 30.0)
        under_pointer = camera.camera_component.screen_to_world.transform_point(anchor)

        publish("zoom", ActionPhase.TRIGGERED, anchor, Vec2(0.0, 1.0))
        run_frames(controller, 60)

        assert camera.camera_component.zoom > ZOOM
        assert_points_close(camera.camera_component.screen_to_world.transform_point(anchor),
                            under_pointer)

    def test_wheel_toward_user_zooms_out(self, controller: CameraController,
                                         camera: CameraEntity) -> None:
        publish("zoom", ActionPhase.TRIGGERED, Vec2(100.0, 50.0), Vec2(0.0, -1.0))
        run_frames(controller, 60)
        assert camera.camera_component.zoom < ZOOM

    @pytest.mark.parametrize("rest_speed, frames", [(0.5, 7), (0.05, 30)])
    def test_zoom_stops_at_the_rest_speed(self, camera: CameraEntity, rest_speed: float,
                                          frames: int) -> None:
        """
        A velocity of 1 that decays by a factor of e every 10 frames falls
        below 0.5 after 6.9 frames, and below 0.05 after just under 30.
        """
        controller = CameraController(zoom_impulse=1.0, zoom_damping=6.0,
                                      zoom_rest_speed=rest_speed)
        controller.set_up()
        controller.possess(camera)
        publish("zoom", ActionPhase.TRIGGERED, Vec2(100.0, 50.0), Vec2(0.0, 1.0))

        run_frames(controller, frames - 1)
        before = camera.camera_component.zoom
        run_frames(controller, 1)
        last_moved = camera.camera_component.zoom
        run_frames(controller, 10)
        controller.tear_down()

        assert last_moved > before
        assert camera.camera_component.zoom == last_moved

    def test_zoom_stays_within_limits(self, camera: CameraEntity) -> None:
        controller = CameraController(min_zoom=8.0, max_zoom=12.0)
        controller.set_up()
        controller.possess(camera)
        for _ in range(20):
            publish("zoom", ActionPhase.TRIGGERED, Vec2(100.0, 50.0), Vec2(0.0, 1.0))
        run_frames(controller, 60)
        assert camera.camera_component.zoom == pytest.approx(12.0)

        for _ in range(40):
            publish("zoom", ActionPhase.TRIGGERED, Vec2(100.0, 50.0), Vec2(0.0, -1.0))
        run_frames(controller, 60)
        assert camera.camera_component.zoom == pytest.approx(8.0)
        controller.tear_down()
