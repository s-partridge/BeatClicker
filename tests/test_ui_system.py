"""Tests that the UI gets input first, and that only what it does not use goes on."""

from typing import Any, Iterator

import pygame
import pytest

from beatclicker.engine import engine
from beatclicker.engine.systems.input_system import (
    INPUT_ACTION_CHANNEL,
    ActionPhase,
    InputAction,
    InputSystem,
)
from beatclicker.engine.systems.ui_system import UISystem
from beatclicker.engine.widgets import Button, Container, Label, Panel
from beatclicker.engine.widgets.widget_context import WidgetContext

LEFT, RIGHT = 1, 3

# A panel from (0, 0) to (200, 100), with a button from (10, 10) to (60, 40)
ON_BUTTON = (30, 20)
ON_PANEL = (150, 80)
OUTSIDE = (400, 300)


def press(position: tuple[int, int], button: int = LEFT) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=button)


def release(position: tuple[int, int], button: int = LEFT) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=position, button=button)


def move(position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(1, 1), buttons=(0, 0, 0))


def wheel() -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1)


class Screen:
    """The UI and the game's input, connected in the order the engine does it."""

    def __init__(self) -> None:
        self.ui = UISystem()
        self.input = InputSystem()
        self.input.bind_mouse_button(LEFT, "select")
        self.input.bind_mouse_button(RIGHT, "pan")
        self.input.bind_wheel("zoom")
        self.clicks: list[str] = []
        self.actions: list[tuple[str, ActionPhase]] = []

    def send(self, *events: pygame.event.Event) -> None:
        """Send events to the UI, then to the game if the UI does not use them."""
        for event in events:
            if not self.ui.handle_event(event):
                self.input.handle_event(event)

    def add_panel(self, name: str, z_index: int = 0, has_button: bool = True) -> WidgetContext:
        """Add a panel, whose button adds the panel's name to the clicks."""
        def on_click() -> None:
            self.clicks.append(name)

        panel = Panel((0, 0), 200, 100)
        if has_button:
            panel.add_child(Button((10, 10), 50, 30, on_click=on_click))
        context = WidgetContext(panel, z_index)
        context.set_up()
        return context

    def on_action(self, action: InputAction) -> None:
        self.actions.append((action.name, action.phase))


@pytest.fixture
def screen() -> Iterator[Screen]:
    pygame.font.init()
    screen = Screen()
    subscription = engine.event_dispatcher.subscribe(INPUT_ACTION_CHANNEL, screen.on_action)
    screen.ui.set_up()
    screen.input.set_up()
    yield screen
    screen.input.tear_down()
    screen.ui.tear_down()
    engine.event_dispatcher.unsubscribe(INPUT_ACTION_CHANNEL, subscription)
    pygame.font.quit()


# --- Clicks ---

def test_button_click_does_not_reach_the_game(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(press(ON_BUTTON), release(ON_BUTTON))
    assert screen.clicks == ["panel"]
    assert screen.actions == []


@pytest.mark.parametrize("button", [LEFT, RIGHT])
def test_empty_part_of_a_panel_blocks_the_game(screen: Screen, button: int) -> None:
    screen.add_panel("panel")
    screen.send(press(ON_PANEL, button), release(ON_PANEL, button))
    assert screen.clicks == []
    assert screen.actions == []


def test_click_outside_the_ui_reaches_the_game(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(press(OUTSIDE), release(OUTSIDE))
    assert screen.actions == [("select", ActionPhase.PRESSED), ("select", ActionPhase.RELEASED)]


def test_hidden_ui_does_not_block_the_game_or_get_clicks(screen: Screen) -> None:
    screen.add_panel("panel").visible = False
    screen.send(press(ON_BUTTON), release(ON_BUTTON))
    assert screen.clicks == []
    assert len(screen.actions) == 2


def test_torn_down_ui_does_not_block_the_game(screen: Screen) -> None:
    screen.add_panel("panel").tear_down()
    screen.send(press(ON_BUTTON))
    assert screen.actions == [("select", ActionPhase.PRESSED)]


# --- UI over UI ---

def test_topmost_panel_gets_the_click(screen: Screen) -> None:
    """The upper panel is added first, so order of adding must not matter."""
    screen.add_panel("upper", z_index=2)
    screen.add_panel("lower", z_index=1)
    screen.send(press(ON_BUTTON))
    assert screen.clicks == ["upper"]


def test_button_behind_an_empty_panel_cannot_be_clicked(screen: Screen) -> None:
    screen.add_panel("lower", z_index=1)
    screen.add_panel("upper", z_index=2, has_button=False)
    screen.send(press(ON_BUTTON))
    assert screen.clicks == []
    assert screen.actions == []


def test_button_behind_a_sibling_widget_cannot_be_clicked(screen: Screen) -> None:
    root = Container()
    root.add_child(Button((10, 10), 50, 30, on_click=fail_if_clicked, z_index=0))
    root.add_child(Panel((0, 0), 200, 100, z_index=1))
    WidgetContext(root, 0).set_up()
    screen.send(press(ON_BUTTON))
    assert screen.actions == []


def fail_if_clicked() -> None:
    """Fail the test if a covered button is clicked."""
    pytest.fail("A covered button was clicked")


def test_hidden_or_disabled_widget_is_not_clicked(screen: Screen) -> None:
    """A disabled button still covers what is behind it, and a hidden one does not."""
    disabled = Button((0, 0), 50, 50, on_click=fail_if_clicked)
    disabled.enabled = False
    hidden = Button((100, 0), 50, 50, on_click=fail_if_clicked)
    hidden.visible = False
    root = Container()
    root.add_child(disabled)
    root.add_child(hidden)
    WidgetContext(root, 0).set_up()

    screen.send(press((25, 25)), release((25, 25)))
    assert screen.actions == []
    screen.send(press((125, 25)))
    assert screen.actions == [("select", ActionPhase.PRESSED)]


def test_label_alone_does_not_block_the_game(screen: Screen) -> None:
    WidgetContext(Label((0, 0), "Some text"), 0).set_up()
    screen.send(press((10, 5)))
    assert screen.actions == [("select", ActionPhase.PRESSED)]


# --- Presses that move between the UI and the game ---

def test_press_on_the_ui_released_over_the_game_stays_with_the_ui(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(press(ON_PANEL), move(OUTSIDE), release(OUTSIDE))
    assert screen.actions == []


def test_drag_in_the_game_is_not_interrupted_by_the_ui(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(press(OUTSIDE, RIGHT), move(ON_BUTTON), release(ON_BUTTON, RIGHT))
    assert screen.actions == [("pan", ActionPhase.PRESSED), ("pan", ActionPhase.MOVED),
                              ("pan", ActionPhase.RELEASED)]
    assert screen.clicks == []


def test_release_stays_with_the_ui_when_the_click_hides_it(screen: Screen) -> None:
    context = screen.add_panel("panel")
    screen.send(press(ON_BUTTON))
    context.visible = False
    screen.send(release(ON_BUTTON))
    assert screen.actions == []


def test_next_press_after_a_ui_press_can_reach_the_game(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(press(ON_PANEL), release(OUTSIDE), press(OUTSIDE))
    assert screen.actions == [("select", ActionPhase.PRESSED)]


# --- Wheel, movement, and keys ---

def test_wheel_goes_to_whatever_is_under_the_pointer(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.send(move(ON_PANEL), wheel())
    assert screen.actions == []
    screen.send(move(OUTSIDE), wheel())
    assert screen.actions == [("zoom", ActionPhase.TRIGGERED)]


def test_button_stops_showing_hover_when_the_pointer_leaves(screen: Screen) -> None:
    button = Button((10, 10), 50, 30)
    WidgetContext(button, 0).set_up()
    screen.send(move(ON_BUTTON))
    assert button.hover
    screen.send(move(OUTSIDE))
    assert not button.hover


def test_keys_the_ui_does_not_use_reach_the_game(screen: Screen) -> None:
    screen.add_panel("panel")
    screen.input.bind_key(pygame.K_a, "attack")
    screen.send(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
    assert screen.actions == [("attack", ActionPhase.PRESSED)]
