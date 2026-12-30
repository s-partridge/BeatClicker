"""
Input system that maps raw input to named actions.

The game binds keys, mouse buttons, and the mouse wheel to action names.
InputSystem turns pygame input events into InputAction events, published on
INPUT_ACTION_CHANNEL through the EventDispatcher, so that gameplay reads
actions rather than keys. The engine gives no input a built-in meaning.

Only bound input is consumed. Unbound input passes through to anything else
that handles events.

Classes:
    ActionPhase: What happened to an action
    InputAction: One action event
    InputSystem: System that publishes actions for bound input

Constants:
    INPUT_ACTION_CHANNEL: Channel InputAction events are published on
    CLICK_DISTANCE: How far the pointer can move during a click
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING, Any

import pygame

from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.system import System

if TYPE_CHECKING:
    from beatclicker.engine.systems.event_dispatcher import EventDispatcher

# Channel InputAction events are published on, as the keyword argument "action"
INPUT_ACTION_CHANNEL = "input_action"

# How far the pointer can move between pressing and releasing a mouse button, in
# pixels, for it to count as a click and not a drag
CLICK_DISTANCE = 5.0

# Identifies one physical input that can hold an action: ("key", key code) or
# ("button", mouse button number)
_Source = tuple[str, int]


class ActionPhase(Enum):
    """
    What happened to an action.

    PRESSED: a bound key or button went down, and the action became held.
    RELEASED: the last bound key or button holding the action went up.
    MOVED: the pointer moved while the action was held by a mouse button.
    TRIGGERED: the bound mouse wheel turned, or a bound button was clicked.
    """

    PRESSED = auto()
    RELEASED = auto()
    MOVED = auto()
    TRIGGERED = auto()


@dataclass(frozen=True)
class InputAction:
    """
    One action event.

    :ivar name: The action's name, as bound
    :vartype name: str
    :ivar phase: What happened
    :vartype phase: ActionPhase
    :ivar position: Pointer position in screen pixels when it happened
    :vartype position: Vec2
    :ivar delta: Pointer movement in pixels for MOVED, or wheel direction for
                 TRIGGERED (positive y is away from the user). Zero otherwise.
    :vartype delta: Vec2
    """

    name: str
    phase: ActionPhase
    position: Vec2
    delta: Vec2 = Vec2()


class InputSystem(System):
    """
    System that publishes named actions for bound input.

    Several inputs may be bound to one action. The action is held while any
    of them is down: PRESSED is published when the first goes down, and
    RELEASED when the last comes up.

    A mouse button can also be bound to a second action for clicks, such as to
    pan while it is dragged and do something else when it is clicked. The click is
    published when the button comes up, because until then it could still become a
    drag. The action that the button holds is published either way.

    Instance Variables
    ==================

    :ivar _key_bindings: Action names by pygame key code
    :vartype _key_bindings: dict[int, str]
    :ivar _button_bindings: Action names by mouse button number
    :vartype _button_bindings: dict[int, str]
    :ivar _click_bindings: Action names for clicks, by mouse button number
    :vartype _click_bindings: dict[int, str]
    :ivar _click_starts: Where each button that could still be clicked went down
    :vartype _click_starts: dict[int, Vec2]
    :ivar _wheel_action: Action name bound to the mouse wheel, if any
    :vartype _wheel_action: str or None
    :ivar _held_sources: For each held action, the inputs holding it
    :vartype _held_sources: dict[str, set[tuple[str, int]]]
    :ivar _pointer: Last known pointer position in screen pixels
    :vartype _pointer: Vec2
    :ivar _dispatcher: The EventDispatcher, available after set_up()
    :vartype _dispatcher: EventDispatcher or None
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize the input system with no bindings.

        :param name: Human-readable name. Defaults to "InputSystem".
        :type name: str or None
        """
        super().__init__(name)
        self._key_bindings: dict[int, str] = {}
        self._button_bindings: dict[int, str] = {}
        self._click_bindings: dict[int, str] = {}
        self._click_starts: dict[int, Vec2] = {}
        self._wheel_action: str | None = None
        self._held_sources: dict[str, set[_Source]] = {}
        self._pointer: Vec2 = Vec2()
        self._dispatcher: EventDispatcher | None = None

    @property
    def pointer_position(self) -> Vec2:
        """
        Get the last known pointer position.

        :returns: Position in screen pixels
        :rtype: Vec2
        """
        return self._pointer

    def bind_key(self, key: int, action: str) -> None:
        """
        Bind a key to an action, replacing any earlier binding for the key.

        :param key: A pygame key code, such as pygame.K_ESCAPE
        :type key: int
        :param action: The action's name
        :type action: str
        """
        self._key_bindings[key] = action

    def bind_mouse_button(self, button: int, action: str) -> None:
        """
        Bind a mouse button to an action, replacing any earlier binding for
        the button.

        :param button: A pygame mouse button number: 1 left, 2 middle, 3 right
        :type button: int
        :param action: The action's name
        :type action: str
        """
        self._button_bindings[button] = action

    def bind_mouse_click(self, button: int, action: str) -> None:
        """
        Bind clicking a mouse button to an action, replacing any earlier
        binding for clicking it.

        This is separate from what the button holds, so one button can have both.

        :param button: A pygame mouse button number: 1 left, 2 middle, 3 right
        :type button: int
        :param action: The action's name
        :type action: str
        """
        self._click_bindings[button] = action

    def bind_wheel(self, action: str) -> None:
        """
        Bind the mouse wheel to an action, replacing any earlier binding.

        :param action: The action's name
        :type action: str
        """
        self._wheel_action = action

    def is_held(self, action: str) -> bool:
        """
        Check whether an action is held.

        :param action: The action's name
        :type action: str
        :returns: True if any input bound to the action is down
        :rtype: bool
        """
        return action in self._held_sources

    def handle_event(self, event: Any) -> bool:
        """
        Turn a pygame input event into an action event, if it is bound.

        :param event: A pygame event
        :type event: pygame.event.Event
        :returns: True if the event was bound and consumed
        :rtype: bool
        """
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            self._pointer = Vec2(float(event.pos[0]), float(event.pos[1]))

        if event.type == pygame.KEYDOWN:
            return self._press(self._key_bindings.get(event.key), ("key", event.key))
        if event.type == pygame.KEYUP:
            return self._release(self._key_bindings.get(event.key), ("key", event.key))
        if event.type == pygame.MOUSEBUTTONDOWN:
            is_held = self._press(self._button_bindings.get(event.button),
                                  ("button", event.button))
            return self._start_click(event.button) or is_held
        if event.type == pygame.MOUSEBUTTONUP:
            was_held = self._release(self._button_bindings.get(event.button),
                                     ("button", event.button))
            return self._finish_click(event.button) or was_held
        if event.type == pygame.MOUSEMOTION:
            self._rule_out_clicks()
            return self._move(Vec2(float(event.rel[0]), float(event.rel[1])))
        if event.type == pygame.MOUSEWHEEL and self._wheel_action is not None:
            self._publish(self._wheel_action, ActionPhase.TRIGGERED,
                          Vec2(float(event.x), float(event.y)))
            return True
        return False

    def _on_set_up(self) -> None:
        """
        Look up the EventDispatcher.
        """
        super()._on_set_up()
        from beatclicker.engine import engine
        self._dispatcher = engine.event_dispatcher

    def _on_tear_down(self) -> None:
        """
        Forget held actions and the EventDispatcher.
        """
        self._held_sources.clear()
        self._click_starts.clear()
        self._dispatcher = None
        super()._on_tear_down()

    def _press(self, action: str | None, source: _Source) -> bool:
        """
        Record that an input went down, publishing PRESSED if it is the first
        holding its action.

        :param action: The action bound to the input, or None if unbound
        :type action: str or None
        :param source: The input
        :type source: tuple[str, int]
        :returns: True if the input is bound
        :rtype: bool
        """
        if action is None:
            return False
        sources = self._held_sources.setdefault(action, set())
        first = not sources
        sources.add(source)
        if first:
            self._publish(action, ActionPhase.PRESSED)
        return True

    def _release(self, action: str | None, source: _Source) -> bool:
        """
        Record that an input went up, publishing RELEASED if it was the last
        holding its action.

        :param action: The action bound to the input, or None if unbound
        :type action: str or None
        :param source: The input
        :type source: tuple[str, int]
        :returns: True if the input is bound
        :rtype: bool
        """
        if action is None:
            return False
        sources = self._held_sources.get(action)
        if sources is None or source not in sources:
            return True
        sources.discard(source)
        if not sources:
            del self._held_sources[action]
            self._publish(action, ActionPhase.RELEASED)
        return True

    def _move(self, delta: Vec2) -> bool:
        """
        Publish MOVED for every action held by a mouse button.

        :param delta: Pointer movement in pixels
        :type delta: Vec2
        :returns: True if any action was published
        :rtype: bool
        """
        dragged = [action for action, sources in self._held_sources.items()
                   if any(kind == "button" for kind, _ in sources)]
        for action in dragged:
            self._publish(action, ActionPhase.MOVED, delta)
        return bool(dragged)

    def _start_click(self, button: int) -> bool:
        """
        Remember where a button went down, in case it becomes a click.

        :param button: The mouse button number
        :type button: int
        :returns: True if clicking the button is bound
        :rtype: bool
        """
        if button not in self._click_bindings:
            return False
        self._click_starts[button] = self._pointer
        return True

    def _rule_out_clicks(self) -> None:
        """
        Forget every button that the pointer has moved too far for.

        It stays a drag even if the pointer comes back.
        """
        self._click_starts = {
            button: start for button, start in self._click_starts.items()
            if start.distance_to(self._pointer) <= CLICK_DISTANCE}

    def _finish_click(self, button: int) -> bool:
        """
        Publish TRIGGERED for a button that came up, if it was clicked.

        :param button: The mouse button number
        :type button: int
        :returns: True if clicking the button is bound
        :rtype: bool
        """
        # The button can come up somewhere that no motion was reported for
        self._rule_out_clicks()
        if self._click_starts.pop(button, None) is not None:
            self._publish(self._click_bindings[button], ActionPhase.TRIGGERED)
        return button in self._click_bindings

    def _publish(self, action: str, phase: ActionPhase, delta: Vec2 = Vec2()) -> None:
        """
        Publish an action event at the current pointer position.

        :param action: The action's name
        :type action: str
        :param phase: What happened
        :type phase: ActionPhase
        :param delta: Pointer movement or wheel direction. Defaults to zero.
        :type delta: Vec2
        """
        if self._dispatcher is not None:
            self._dispatcher.publish(INPUT_ACTION_CHANNEL,
                                     action=InputAction(action, phase, self._pointer, delta))
