"""Tests for FrameStatsContext and VisibilityController."""

from typing import Iterator

import pygame
import pytest

from beatclicker.engine import engine
from beatclicker.engine.controllers.visibility_controller import VisibilityController
from beatclicker.engine.entity import Entity
from beatclicker.engine.math import Vec2
from beatclicker.engine.systems.chrono import Chrono
from beatclicker.engine.systems.frame_timings import FramePhase
from beatclicker.engine.systems.input_system import (
    INPUT_ACTION_CHANNEL,
    ActionPhase,
    InputAction,
)
from beatclicker.engine.widgets.frame_stats_context import (
    REFRESH_INTERVAL,
    FrameStatsContext,
)

TOGGLE_ACTION = "toggle_frame_stats"


@pytest.fixture(autouse=True)
def fonts() -> Iterator[None]:
    """Labels load a font when created."""
    pygame.font.init()
    yield
    pygame.font.quit()


@pytest.fixture
def chrono() -> Chrono:
    """A Chrono at 50 frames per second, with a 20 ms budget and two recorded frames."""
    chrono = Chrono(target_fps=50)
    chrono.timings.add_frame(0.02, {FramePhase.EVENTS: 0.001, FramePhase.FIXED_UPDATE: 0.001,
                                    FramePhase.UPDATE: 0.001, FramePhase.RENDER: 0.005})
    chrono.timings.add_frame(0.02, {FramePhase.EVENTS: 0.001, FramePhase.FIXED_UPDATE: 0.001,
                                    FramePhase.UPDATE: 0.003, FramePhase.RENDER: 0.007})
    return chrono


def get_text(labels: tuple) -> list[str]:
    """Get the text of a row's labels."""
    return [label.text for label in labels]


def publish(name: str, phase: ActionPhase = ActionPhase.PRESSED) -> None:
    """Publish an action the way InputSystem does."""
    engine.event_dispatcher.publish(INPUT_ACTION_CHANNEL, action=InputAction(name, phase, Vec2()))


# --- FrameStatsContext ---

class TestFrameStatsContext:
    def test_first_update_shows_the_timings(self, chrono: Chrono) -> None:
        """Update combines both update phases, and work includes events."""
        context = FrameStatsContext(chrono)
        context.update(0.02)
        assert context._fps_label.text == "50 FPS"
        assert get_text(context._update_labels) == ["3.0 ms", "worst 4.0 ms"]
        assert get_text(context._draw_labels) == ["6.0 ms", "worst 7.0 ms"]
        assert get_text(context._work_labels) == ["10.0 ms", "50% of frame"]

    def test_uncapped_frame_rate_leaves_out_the_share(self, chrono: Chrono) -> None:
        chrono.target_fps = 0
        context = FrameStatsContext(chrono)
        context.update(0.02)
        assert get_text(context._work_labels) == ["10.0 ms", ""]

    def test_shows_zeros_before_any_frame_is_recorded(self) -> None:
        context = FrameStatsContext(Chrono())
        context.update(0.02)
        assert context._fps_label.text == "0 FPS"
        assert get_text(context._work_labels) == ["0.0 ms", "0% of frame"]

    def test_text_changes_only_when_a_refresh_is_due(self, chrono: Chrono) -> None:
        context = FrameStatsContext(chrono)
        context.update(0.02)
        chrono.timings.add_frame(0.96, {FramePhase.RENDER: 0.9})

        context.update(REFRESH_INTERVAL / 2.0)
        assert context._fps_label.text == "50 FPS"

        context.update(REFRESH_INTERVAL / 2.0)
        assert context._fps_label.text == "3 FPS"

    def test_text_is_current_when_shown_again(self, chrono: Chrono) -> None:
        context = FrameStatsContext(chrono)
        context.update(0.02)
        context.visible = False
        chrono.timings.add_frame(0.96, {FramePhase.RENDER: 0.9})
        context.update(0.02)
        assert context._fps_label.text == "50 FPS"

        context.visible = True
        context.update(0.02)
        assert context._fps_label.text == "3 FPS"

    def test_paints_only_while_visible(self, chrono: Chrono) -> None:
        surface = pygame.Surface((300, 200))
        context = FrameStatsContext(chrono, position=(10, 10), visible=False)
        context.update(0.02)
        context.paint_context(surface)
        assert surface.get_at((11, 11))[:3] == (0, 0, 0)

        context.visible = True
        context.paint_context(surface)
        assert surface.get_at((11, 11))[:3] != (0, 0, 0)

    def test_text_fits_inside_the_panel(self) -> None:
        """Uses times far longer than a playable frame."""
        chrono = Chrono()
        chrono.timings.add_frame(2.0, {FramePhase.UPDATE: 0.9999, FramePhase.RENDER: 0.9999})
        context = FrameStatsContext(chrono)
        context.update(0.02)
        panel = context._root
        for label in panel._children:
            text_rect = pygame.Rect(label.position, label.font.size(label.text))
            assert panel.rect.contains(text_rect)


# --- VisibilityController ---

class TestVisibilityController:
    @pytest.fixture
    def context(self, chrono: Chrono) -> FrameStatsContext:
        return FrameStatsContext(chrono, visible=False)

    @pytest.fixture
    def controller(self, context: FrameStatsContext) -> Iterator[VisibilityController]:
        controller = VisibilityController(TOGGLE_ACTION)
        controller.possess(context)
        controller.set_up()
        yield controller
        controller.tear_down()

    def test_each_press_toggles(self, controller: VisibilityController,
                                context: FrameStatsContext) -> None:
        publish(TOGGLE_ACTION)
        assert context.visible is True
        publish(TOGGLE_ACTION)
        assert context.visible is False

    def test_release_does_not_toggle(self, controller: VisibilityController,
                                     context: FrameStatsContext) -> None:
        publish(TOGGLE_ACTION, ActionPhase.RELEASED)
        assert context.visible is False

    def test_other_actions_do_not_toggle(self, controller: VisibilityController,
                                         context: FrameStatsContext) -> None:
        publish("select")
        assert context.visible is False

    def test_released_target_is_not_toggled(self, controller: VisibilityController,
                                            context: FrameStatsContext) -> None:
        controller.release()
        publish(TOGGLE_ACTION)
        assert context.visible is False

    def test_possessing_something_else_raises(self) -> None:
        with pytest.raises(TypeError):
            VisibilityController(TOGGLE_ACTION).possess(Entity())
