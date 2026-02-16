"""
Base class for UI elements in the widget hierarchy.

Widgets are visual UI elements that can handle events, update state, and render
to a surface. They support composition via components (Broadcaster, Listener)
and have visibility/enabled flags for lifecycle control.

Widgets are NOT Systems - they form a separate hierarchy managed by UISystem.

Classes:
    Widget: ABC for all UI elements
"""

from abc import ABC, abstractmethod
from typing import Any

import pygame

from beatclicker.engine.component import Component


# Z-index constants for widget layering
Z_BACKGROUND = 0
Z_CONTENT = 10
Z_OVERLAY = 20
Z_PANEL = 30
Z_MENU = 40
Z_DROPDOWN = 50
Z_MODAL = 100


# Module-level counter for unique widget IDs
_next_widget_id = 0


def _allocate_widget_id() -> int:
    """
    Allocate a unique widget ID.

    :returns: The next available widget ID
    :rtype: int
    """
    global _next_widget_id
    widget_id = _next_widget_id
    _next_widget_id += 1
    return widget_id


class Widget(ABC):
    """
    Abstract base class for UI elements.

    Widgets are visual components that handle events, update each frame, and
    render to a surface. Each widget has a unique ID, z-index for layering,
    and visibility/enabled flags.

    Widgets can own Components (Broadcaster, Listener) for event communication.
    Component lifecycle is managed automatically via add_component() and
    tear_down().

    Lifecycle Hooks
    ===============

    :ivar handle_event: Process input events; return True if consumed
    :ivar update: Called each frame with delta time
    :ivar draw: Render to the provided surface
    :ivar tear_down: Release resources (tears down components first)

    Instance Variables
    ==================

    :ivar z_index: Render order (higher = on top)
    :vartype z_index: int
    :ivar visible: If False, draw() is skipped
    :vartype visible: bool
    :ivar enabled: If False, handle_event() is skipped
    :vartype enabled: bool
    :ivar _widget_id: Unique identifier assigned at creation (read-only via property)
    :vartype _widget_id: int
    :ivar _components: Components owned by this widget
    :vartype _components: list[Component]
    """

    def __init__(self, z_index: int = Z_CONTENT) -> None:
        """
        Initialize the widget.

        :param z_index: Render order (higher = on top). Defaults to Z_CONTENT.
        :type z_index: int
        """
        self._widget_id: int = _allocate_widget_id()
        self.z_index: int = z_index
        self.visible: bool = True
        self.enabled: bool = True
        self._components: list[Component] = []

    @property
    def widget_id(self) -> int:
        """
        Unique identifier for this widget (read-only).

        :returns: The widget's unique ID
        :rtype: int
        """
        return self._widget_id

    def add_component(self, component: Component) -> None:
        """
        Add a component to this widget.

        The component's set_up() hook is called after adding.

        :param component: The component to add
        :type component: Component
        """
        self._components.append(component)
        component.set_up()

    def handle_event(self, event: Any) -> bool:
        """
        Process an input event.

        Override to handle events. Return True if this widget consumed the
        event (preventing further propagation), False otherwise.

        :param event: The event to handle (typically a pygame event)
        :type event: Any
        :returns: True if event was consumed, False otherwise
        :rtype: bool
        """
        return False

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        Override to update widget state each frame.

        :param dt: Time elapsed since last frame in milliseconds
        :type dt: float
        """
        pass

    @abstractmethod
    def draw(self, surface: pygame.Surface) -> None:
        """
        Render the widget to a surface.

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        ...

    def tear_down(self) -> None:
        """
        Release resources before destruction.

        Tears down all components first, then performs widget-specific cleanup.
        Override to release resources. Be sure to call super().tear_down() to
        ensure components are cleaned up.
        """
        for component in self._components:
            component.tear_down()
        self._components.clear()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self._widget_id}, z={self.z_index})"
