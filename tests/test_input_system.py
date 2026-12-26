"""Tests for InputSystem."""

from typing import Iterator

import pygame
import pytest

from beatclicker.engine import engine
from beatclicker.engine.math import Vec2
from beatclicker.engine.systems.input_system import (
    INPUT_ACTION_CHANNEL,
    ActionPhase,
    InputAction,
    InputSystem,
)


class ActionRecorder:
    """Records every published action."""

    def __init__(self) -> None:
        self.actions: list[InputAction] = []

    def on_action(self, action: InputAction) -> None:
        self.actions.append(action)

    def get_phases(self) -> list[tuple[str, ActionPhase]]:
        return [(action.name, action.phase) for action in self.actions]


@pytest.fixture
def recorder() -> Iterator[ActionRecorder]:
    recorder = ActionRecorder()
    subscription = engine.event_dispatcher.subscribe(INPUT_ACTION_CHANNEL, recorder.on_action)
    yield recorder
    engine.event_dispatcher.unsubscribe(INPUT_ACTION_CHANNEL, subscription)


@pytest.fixture
def input_system() -> Iterator[InputSystem]:
    system = InputSystem()
    system.bind_key(pygame.K_ESCAPE, "quit")
    system.bind_key(pygame.K_LEFT, "pan_left")
    system.bind_key(pygame.K_a, "pan_left")
    system.bind_mouse_button(1, "select")
    system.bind_mouse_button(2, "pan")
    system.set_up()
    yield system
    system.tear_down()


def key_down(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def key_up(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYUP, key=key)


def button_down(button: int, position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=position)


def button_up(button: int, position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=position)


def motion(position: tuple[int, int], movement: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=movement, buttons=(0, 0, 0))


def wheel(steps: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=steps)


# --- Keys ---

class TestKeys:
    def test_bound_key_presses_and_releases(self, input_system: InputSystem,
                                            recorder: ActionRecorder) -> None:
        assert input_system.handle_event(key_down(pygame.K_ESCAPE)) is True
        assert input_system.is_held("quit")
        assert input_system.handle_event(key_up(pygame.K_ESCAPE)) is True
        assert not input_system.is_held("quit")
        assert recorder.get_phases() == [("quit", ActionPhase.PRESSED), ("quit", ActionPhase.RELEASED)]

    def test_unbound_key_passes_through(self, input_system: InputSystem,
                                        recorder: ActionRecorder) -> None:
        assert input_system.handle_event(key_down(pygame.K_z)) is False
        assert recorder.actions == []

    def test_two_keys_hold_one_action(self, input_system: InputSystem,
                                      recorder: ActionRecorder) -> None:
        """The action is pressed by the first key down and released by the last key up."""
        input_system.handle_event(key_down(pygame.K_LEFT))
        input_system.handle_event(key_down(pygame.K_a))
        input_system.handle_event(key_up(pygame.K_LEFT))
        assert input_system.is_held("pan_left")
        input_system.handle_event(key_up(pygame.K_a))
        assert recorder.get_phases() == [("pan_left", ActionPhase.PRESSED),
                                         ("pan_left", ActionPhase.RELEASED)]

    def test_release_without_press_publishes_nothing(self, input_system: InputSystem,
                                                     recorder: ActionRecorder) -> None:
        assert input_system.handle_event(key_up(pygame.K_ESCAPE)) is True
        assert recorder.actions == []

    def test_rebinding_replaces_the_action(self, input_system: InputSystem,
                                           recorder: ActionRecorder) -> None:
        input_system.bind_key(pygame.K_ESCAPE, "menu")
        input_system.handle_event(key_down(pygame.K_ESCAPE))
        assert recorder.get_phases() == [("menu", ActionPhase.PRESSED)]


# --- Mouse buttons and the pointer ---

class TestPointer:
    def test_button_action_carries_position(self, input_system: InputSystem,
                                            recorder: ActionRecorder) -> None:
        input_system.handle_event(button_down(1, (120, 45)))
        assert recorder.actions == [InputAction("select", ActionPhase.PRESSED, Vec2(120, 45))]

    def test_motion_while_dragging_publishes_moved(self, input_system: InputSystem,
                                                   recorder: ActionRecorder) -> None:
        input_system.handle_event(button_down(2, (100, 100)))
        assert input_system.handle_event(motion((110, 95), (10, -5))) is True
        input_system.handle_event(button_up(2, (110, 95)))
        assert recorder.actions == [
            InputAction("pan", ActionPhase.PRESSED, Vec2(100, 100)),
            InputAction("pan", ActionPhase.MOVED, Vec2(110, 95), Vec2(10, -5)),
            InputAction("pan", ActionPhase.RELEASED, Vec2(110, 95)),
        ]

    def test_motion_without_drag_passes_through(self, input_system: InputSystem,
                                                recorder: ActionRecorder) -> None:
        assert input_system.handle_event(motion((50, 60), (3, 4))) is False
        assert recorder.actions == []
        assert input_system.pointer_position == Vec2(50, 60)

    def test_key_held_action_is_not_dragged(self, input_system: InputSystem,
                                            recorder: ActionRecorder) -> None:
        input_system.handle_event(key_down(pygame.K_LEFT))
        assert input_system.handle_event(motion((50, 60), (3, 4))) is False
        assert recorder.get_phases() == [("pan_left", ActionPhase.PRESSED)]

    def test_unbound_button_passes_through(self, input_system: InputSystem,
                                           recorder: ActionRecorder) -> None:
        """Wheel steps also arrive as buttons 4 and 5, which are not bound here."""
        assert input_system.handle_event(button_down(4, (0, 0))) is False
        assert recorder.actions == []


# --- The wheel ---

class TestWheel:
    def test_bound_wheel_triggers_at_pointer(self, input_system: InputSystem,
                                             recorder: ActionRecorder) -> None:
        input_system.bind_wheel("zoom")
        input_system.handle_event(motion((300, 200), (0, 0)))
        assert input_system.handle_event(wheel(-1)) is True
        assert recorder.actions == [
            InputAction("zoom", ActionPhase.TRIGGERED, Vec2(300, 200), Vec2(0, -1)),
        ]

    def test_unbound_wheel_passes_through(self, input_system: InputSystem,
                                          recorder: ActionRecorder) -> None:
        assert input_system.handle_event(wheel(1)) is False
        assert recorder.actions == []


# --- Lifecycle ---

def test_tear_down_forgets_held_actions(input_system: InputSystem) -> None:
    input_system.handle_event(key_down(pygame.K_ESCAPE))
    input_system.tear_down()
    assert not input_system.is_held("quit")
