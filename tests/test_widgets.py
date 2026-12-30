"""Tests for text widgets."""

from typing import Iterator

import pygame
import pytest

from beatclicker.engine.widgets import Button, Label

WHITE = (255, 255, 255)
RED = (255, 0, 0)


@pytest.fixture(autouse=True)
def fonts() -> Iterator[None]:
    """Text widgets load a font when created."""
    pygame.font.init()
    yield
    pygame.font.quit()


def paint(widget: Label | Button) -> bytes:
    """Paint a widget onto a blank surface and return its pixels."""
    surface = pygame.Surface((200, 50))
    widget.paint(surface)
    return pygame.image.tobytes(surface, "RGB")


def test_label_matches_a_new_label_after_each_change() -> None:
    label = Label((5, 5), "before", 20, WHITE)
    paint(label)

    label.set_text("after")
    assert paint(label) == paint(Label((5, 5), "after", 20, WHITE))

    label.color = RED
    assert paint(label) == paint(Label((5, 5), "after", 20, RED))

    label.font = pygame.font.Font(None, 30)
    assert paint(label) == paint(Label((5, 5), "after", 30, RED))


def test_label_renders_unchanged_text_once() -> None:
    label = Label((5, 5), "text")
    first = label._text_image.get_image(label.font, label.text, label.color)
    paint(label)
    assert label._text_image.get_image(label.font, label.text, label.color) is first


def test_disabled_button_takes_clicks_but_does_nothing() -> None:
    clicks = []

    def on_click() -> None:
        clicks.append(True)

    button = Button((0, 0), 100, 30, "text", on_click=on_click)
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(50, 15), button=1)
    button.is_enabled = False
    assert button.handle_event(event)
    assert clicks == []
    button.is_enabled = True
    assert button.handle_event(event)
    assert clicks == [True]


def test_disabled_button_looks_different_and_ignores_hovering() -> None:
    button = Button((0, 0), 100, 30, "text")
    enabled = paint(button)
    button.is_enabled = False
    disabled = paint(button)
    assert disabled != enabled
    button.hover = True
    assert paint(button) == disabled


def test_button_shows_changed_text() -> None:
    button = Button((0, 0), 100, 30, "before")
    paint(button)
    button.text = "after"
    assert paint(button) == paint(Button((0, 0), 100, 30, "after"))
