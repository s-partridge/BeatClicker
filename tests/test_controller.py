"""Tests for Controller and QuitController."""

from typing import Iterator

import pytest

from beatclicker.engine import engine
from beatclicker.engine.controller import Controller
from beatclicker.engine.controllers.quit_controller import QuitController
from beatclicker.engine.entity import Entity
from beatclicker.engine.math import Vec2
from beatclicker.engine.systems.input_system import (
    INPUT_ACTION_CHANNEL,
    ActionPhase,
    InputAction,
)


class RecordingController(Controller):
    """Controller that records the actions and target changes it receives."""

    def __init__(self, enabled: bool = True) -> None:
        super().__init__(enabled=enabled)
        self.actions: list[InputAction] = []
        self.possessed: list[Entity] = []
        self.released: list[Entity] = []

    def _on_action(self, action: InputAction) -> None:
        self.actions.append(action)

    def _on_possess(self, target: Entity) -> None:
        self.possessed.append(target)

    def _on_release(self, target: Entity) -> None:
        self.released.append(target)


def publish(name: str, phase: ActionPhase = ActionPhase.PRESSED) -> InputAction:
    """Publish an action the way InputSystem does, and return it."""
    action = InputAction(name, phase, Vec2())
    engine.event_dispatcher.publish(INPUT_ACTION_CHANNEL, action=action)
    return action


@pytest.fixture
def controller() -> Iterator[RecordingController]:
    controller = RecordingController()
    controller.set_up()
    yield controller
    controller.tear_down()


# --- Actions ---

class TestActions:
    def test_receives_actions_once_set_up(self, controller: RecordingController) -> None:
        action = publish("select")
        assert controller.actions == [action]

    def test_disabled_controller_ignores_actions(self, controller: RecordingController) -> None:
        controller.enabled = False
        publish("select")
        assert controller.actions == []

    def test_stops_receiving_after_tear_down(self) -> None:
        controller = RecordingController()
        controller.set_up()
        controller.tear_down()
        publish("select")
        assert controller.actions == []


# --- Possession ---

class TestPossession:
    def test_starts_with_no_target(self) -> None:
        assert RecordingController().target is None

    def test_possess_and_release(self) -> None:
        controller = RecordingController()
        target = Entity()
        controller.possess(target)
        assert controller.target is target
        controller.release()
        assert controller.target is None
        assert controller.possessed == [target]
        assert controller.released == [target]

    def test_possessing_a_new_target_releases_the_old(self) -> None:
        controller = RecordingController()
        first, second = Entity(), Entity()
        controller.possess(first)
        controller.possess(second)
        assert controller.target is second
        assert controller.released == [first]

    def test_release_with_no_target_does_nothing(self) -> None:
        controller = RecordingController()
        controller.release()
        assert controller.released == []

    def test_possessing_does_not_set_up_the_target(self) -> None:
        """The controller does not own its target."""
        controller = RecordingController()
        target = Entity()
        controller.set_up()
        controller.possess(target)
        controller.tear_down()
        assert target.state.name == "CREATED"


# --- QuitController ---

class TestQuitController:
    @pytest.fixture
    def quit_controller(self) -> Iterator[QuitController]:
        controller = QuitController()
        controller.set_up()
        engine.running = True
        yield controller
        engine.running = False
        controller.tear_down()

    def test_quit_pressed_stops_the_engine(self, quit_controller: QuitController) -> None:
        publish("quit")
        assert engine.running is False

    def test_other_actions_do_not_stop_the_engine(self, quit_controller: QuitController) -> None:
        publish("select")
        assert engine.running is True

    def test_quit_released_does_not_stop_the_engine(self, quit_controller: QuitController) -> None:
        publish("quit", ActionPhase.RELEASED)
        assert engine.running is True

    def test_custom_action(self) -> None:
        controller = QuitController(action="exit")
        controller.set_up()
        engine.running = True
        publish("exit")
        assert engine.running is False
        controller.tear_down()
