"""Tests for RenderSystem and DrawComponent."""

from typing import Iterator

import pygame
import pytest

from beatclicker.engine import engine
from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.systems.render_system import RenderSystem

WIDTH = 200
HEIGHT = 100
BACKGROUND = (10, 20, 30)


class FakeWindow:
    """Stands in for WindowSystem with an off-screen surface."""

    def __init__(self, log: list[str]) -> None:
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self.width = WIDTH
        self.height = HEIGHT
        self.log = log

    def flip(self) -> None:
        self.log.append("flip")


class RecordingDrawable(DrawComponent):
    """Drawable that records each draw and the transform it received."""

    def __init__(self, label: str, log: list[str], layer: int = 0,
                 transform: TransformComponent | None = None, is_static: bool = False) -> None:
        super().__init__(transform if transform is not None else TransformComponent(), layer,
                         is_static)
        self.label = label
        self.log = log
        self.last_transform: Affine2D | None = None

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        self.log.append(self.label)
        self.last_transform = local_to_screen


class FakeWidgetContext:
    """Stands in for a WidgetContext in the UI pass."""

    def __init__(self, label: str, log: list[str], z_index: int) -> None:
        self.label = label
        self.log = log
        self.z_index = z_index

    def paint_context(self, surface: pygame.Surface) -> None:
        self.log.append(self.label)


@pytest.fixture
def log() -> list[str]:
    return []


@pytest.fixture
def render_system(log: list[str]) -> Iterator[RenderSystem]:
    system = RenderSystem(FakeWindow(log), background_color=BACKGROUND)
    system.set_up()
    yield system
    system.tear_down()


def register_context(context: FakeWidgetContext) -> None:
    """Announce a widget context the way WidgetContext does on set up."""
    engine.event_dispatcher.publish("paint_register", widget_context=context,
                                    z_index=context.z_index)


# --- Frame order ---

def test_frame_draws_scene_then_ui_then_presents(render_system: RenderSystem,
                                                 log: list[str]) -> None:
    for drawable in [RecordingDrawable("layer2", log, layer=2),
                     RecordingDrawable("layer0", log, layer=0),
                     RecordingDrawable("layer1", log, layer=1)]:
        drawable.set_up()
    register_context(FakeWidgetContext("ui20", log, z_index=20))
    register_context(FakeWidgetContext("ui10", log, z_index=10))

    render_system.render()

    assert log == ["layer0", "layer1", "layer2", "ui10", "ui20", "flip"]


def test_same_layer_keeps_registration_order(render_system: RenderSystem,
                                             log: list[str]) -> None:
    for label in ["first", "second", "third"]:
        RecordingDrawable(label, log, layer=5).set_up()

    render_system.render()

    assert log == ["first", "second", "third", "flip"]


def test_frame_clears_to_background(render_system: RenderSystem) -> None:
    surface = render_system._window.surface
    surface.fill((255, 255, 255))

    render_system.render()

    assert surface.get_at((0, 0))[:3] == BACKGROUND
    assert surface.get_at((WIDTH - 1, HEIGHT - 1))[:3] == BACKGROUND


# --- Scene pass ---

def test_drawable_receives_local_to_screen(render_system: RenderSystem,
                                           log: list[str]) -> None:
    """With the default camera (zoom 1), world (2, 1) is 2 right and 1 up from center."""
    drawable = RecordingDrawable("piece", log, transform=TransformComponent(Vec2(2.0, 1.0)))
    drawable.set_up()

    render_system.render()

    screen = drawable.last_transform.transform_point(Vec2())
    assert screen.to_tuple() == pytest.approx((WIDTH / 2.0 + 2.0, HEIGHT / 2.0 - 1.0))


def test_invisible_drawable_is_skipped(render_system: RenderSystem, log: list[str]) -> None:
    drawable = RecordingDrawable("hidden", log)
    drawable.set_up()
    drawable.visible = False

    render_system.render()

    assert log == ["flip"]


def test_torn_down_drawable_is_removed(render_system: RenderSystem, log: list[str]) -> None:
    drawable = RecordingDrawable("gone", log)
    drawable.set_up()
    drawable.tear_down()

    render_system.render()

    assert log == ["flip"]


# --- Static drawables ---

def test_static_drawable_is_drawn_once(render_system: RenderSystem, log: list[str]) -> None:
    RecordingDrawable("board", log, layer=0, is_static=True).set_up()
    RecordingDrawable("piece", log, layer=1).set_up()

    render_system.render()
    render_system.render()

    assert log == ["board", "piece", "flip", "piece", "flip"]


def test_static_drawable_above_a_moving_one_is_drawn_every_frame(render_system: RenderSystem,
                                                                 log: list[str]) -> None:
    """Keeping it in the image under everything else would change the draw order."""
    RecordingDrawable("piece", log, layer=0).set_up()
    RecordingDrawable("frame", log, layer=1, is_static=True).set_up()

    render_system.render()
    render_system.render()

    assert log == ["piece", "frame", "flip", "piece", "frame", "flip"]


def test_view_is_snapped_to_whole_pixels(render_system: RenderSystem, log: list[str]) -> None:
    """The camera puts the origin at (100.3, 50.4), which snaps to (100, 50)."""
    drawable = RecordingDrawable("piece", log)
    drawable.set_up()
    render_system.camera.camera_component.position = Vec2(-0.3, 0.4)

    render_system.render()

    assert drawable.last_transform.transform_point(Vec2()) == Vec2(100.0, 50.0)


# --- UI pass ---

def test_unregistered_context_is_removed(render_system: RenderSystem, log: list[str]) -> None:
    context = FakeWidgetContext("ui", log, z_index=0)
    register_context(context)
    engine.event_dispatcher.publish("paint_unregister", widget_context=context)

    render_system.render()

    assert log == ["flip"]


def test_reorder_changes_paint_order(render_system: RenderSystem, log: list[str]) -> None:
    lower = FakeWidgetContext("lower", log, z_index=10)
    upper = FakeWidgetContext("upper", log, z_index=20)
    register_context(lower)
    register_context(upper)
    engine.event_dispatcher.publish("paint_reorder", widget_context=lower, z_index=30)

    render_system.render()

    assert log == ["upper", "lower", "flip"]


# --- Camera ---

def test_camera_viewport_matches_window(render_system: RenderSystem) -> None:
    assert render_system.camera.camera_component.viewport_size == Vec2(WIDTH, HEIGHT)


def test_camera_unavailable_before_set_up(log: list[str]) -> None:
    system = RenderSystem(FakeWindow(log))
    with pytest.raises(RuntimeError):
        system.camera
