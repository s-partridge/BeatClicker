"""
Backward compatibility module for UI components.

This module maintains the legacy Component ABC for game widgets that
haven't been migrated to the new engine.widgets hierarchy yet.
New code should import from beatclicker.engine.widgets instead.

The concrete Label, Panel, and Button classes have been moved to
engine/widgets/widgets.py and are re-exported here for compatibility.

Classes:
    Component: DEPRECATED - Legacy base class, use engine.widgets.Widget
    Label: Re-exported from engine.widgets
    Panel: Re-exported from engine.widgets
    Button: Re-exported from engine.widgets
"""

from abc import ABC, abstractmethod
from typing import Tuple

import pygame

# Re-export concrete widgets and colors from engine.widgets
from beatclicker.engine.widgets import (
    Label,
    Panel,
    Button,
    COLOR_TEXT,
    COLOR_PANEL_BG,
    COLOR_ACCENT_PRIMARY,
    COLOR_ACCENT_SECONDARY,
)


class Component(ABC):
    """
    DEPRECATED: Legacy base class for UI components.

    This class maintains backward compatibility for game widgets that
    haven't been migrated to the new Widget hierarchy. New code should
    extend Widget, Container, or ReadOnlyView from engine.widgets.

    The key differences from the new Widget ABC:
    - Component stores surface in __init__, Widget passes surface to draw()
    - Component.handle_event() returns None, Widget returns bool
    - Component.update() takes dt in milliseconds, Widget uses seconds

    :ivar surface: The PyGame surface to draw on
    :vartype surface: pygame.Surface
    :ivar position: The (x, y) position of the component
    :vartype position: Tuple[int, int]
    """

    def __init__(self, surface: pygame.Surface,
                 position: Tuple[int, int]) -> None:
        """
        Initialize the component with a surface and position.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the component
        :type position: Tuple[int, int]
        """
        self.surface = surface
        self.position = position

    @abstractmethod
    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        ...

    @abstractmethod
    def update(self, dt: int) -> None:
        """
        Update the component state.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        ...

    @abstractmethod
    def draw(self) -> None:
        """
        Render the component to its surface.
        """
        ...
