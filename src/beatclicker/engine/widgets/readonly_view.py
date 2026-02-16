"""
Base class for display-only widgets.

ReadOnlyView widgets display information but do not respond to events.
They provide sensible defaults for handle_event() (returns False) and
update() (no-op), requiring only draw() to be implemented.

Classes:
    ReadOnlyView: ABC for display-only widgets
"""

from abc import ABC

import pygame

from beatclicker.engine.widgets.widget import Widget


class ReadOnlyView(Widget, ABC):
    """
    Abstract base class for display-only widgets.

    ReadOnlyViews never consume events and have no per-frame update logic
    by default. Subclasses only need to implement draw().

    Override update() if the widget needs animations or time-based behavior.

    Instance Variables
    ==================

    Inherits all instance variables from Widget.
    """

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Process an input event. ReadOnlyViews never consume events.

        :param event: The event to handle
        :type event: pygame.event.Event
        :returns: Always False
        :rtype: bool
        """
        return False

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        No-op by default. Override for animations or time-based behavior.

        :param dt: Time elapsed since last frame in milliseconds
        :type dt: float
        """
        pass
