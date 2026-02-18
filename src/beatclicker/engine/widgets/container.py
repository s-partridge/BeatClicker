"""
Base class for widgets that contain child widgets.

Containers manage a collection of child widgets with z-sorted ordering.
Event routing respects z-order (reverse order, topmost first). Rendering
and lifecycle are handled by the GameElement tree traversal — Container
only manages the z-sort order and event routing logic unique to it.

Classes:
    Container: ABC for widgets that own child widgets
"""

from abc import ABC

import pygame

from beatclicker.engine.widgets.widget import Widget


class Container(Widget, ABC):
    """
    Abstract base class for widgets that contain children.

    Containers maintain their children in z-sorted order. Event routing
    checks enabled and routes in reverse z-order (highest z-index first).
    Update, render, and teardown are managed by the GameElement tree —
    Container adds no behavior of its own for these phases.

    The inherited _children list from GameElement is used for child storage.
    Children added via add_child() are kept sorted by z-index.

    Event Routing
    -------------
    Events are routed to children in reverse z-order (highest z-index first).
    The first child to return True from handle_event() consumes the event.

    Instance Variables
    ==================

    Inherits all instance variables from Widget and GameElement.
    """

    def __init__(self, z_index: int = 0) -> None:
        """
        Initialize the container.

        :param z_index: Render order for this container. Defaults to 0.
        :type z_index: int
        """
        super().__init__(z_index)

    def draw(self, surface: pygame.Surface) -> None:
        """
        Draw all visible child widgets in z-order.

        Subclasses that need their own visual (background, border, etc.)
        should draw it first, then call super().draw(surface) to render
        children on top.

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        for child in self._children:
            widget_child = child if isinstance(child, Widget) else None
            if widget_child is not None and widget_child.visible:
                widget_child.draw(surface)

    def add_child(self, child: Widget) -> None:
        """
        Add a child widget to this container.

        Children are kept sorted by z-index for correct rendering and
        event routing order.

        :param child: The widget to add
        :type child: Widget
        """
        self._children.append(child)
        self._children.sort(key=_get_z_index)

    def remove_child(self, child: Widget) -> None:
        """
        Remove a child widget from this container.

        The child's tear_down() is called before removal.

        :param child: The widget to remove
        :type child: Widget
        """
        if child in self._children:
            child.tear_down()
            self._children.remove(child)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Route an event to child widgets in reverse z-order.

        Events are routed to enabled children from highest z-index first.
        The first child to return True consumes the event.

        :param event: The event to handle
        :type event: pygame.event.Event
        :returns: True if a child consumed the event, False otherwise
        :rtype: bool
        """
        if not self.enabled:
            return False

        # Iterate in reverse z-order (top-first)
        for child in reversed(self._children):
            widget_child = child if isinstance(child, Widget) else None
            if widget_child is not None and widget_child.enabled:
                if widget_child.handle_event(event):
                    return True
        return False


def _get_z_index(widget: Widget) -> int:
    """
    Extract z_index from a widget for sorting.

    :param widget: The widget to get z_index from
    :type widget: Widget
    :returns: The widget's z_index
    :rtype: int
    """
    return widget.z_index
