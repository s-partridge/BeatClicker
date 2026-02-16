"""
Base class for widgets that contain child widgets.

Containers manage a collection of child widgets and automatically delegate
lifecycle operations to them. Event routing respects z-order (top-first),
while rendering draws bottom-first.

Classes:
    Container: ABC for widgets that own child widgets
"""

from abc import ABC

import pygame

from beatclicker.engine.widgets.widget import Widget


class Container(Widget, ABC):
    """
    Abstract base class for widgets that contain children.

    Containers maintain a list of child widgets and delegate lifecycle
    operations to them. Children are stored sorted by z-index for
    efficient rendering and event routing.

    Event Routing
    -------------
    Events are routed to children in reverse z-order (highest z-index first).
    The first child to return True from handle_event() consumes the event.

    Rendering
    ---------
    Children are drawn in z-order (lowest z-index first), so higher z-index
    widgets appear on top.

    Lifecycle
    ---------
    When tear_down() is called, all children are torn down before the
    container itself.

    Instance Variables
    ==================

    :ivar _children: Child widgets owned by this container
    :vartype _children: list[Widget]
    """

    def __init__(self, z_index: int = 0) -> None:
        """
        Initialize the container.

        :param z_index: Render order for this container. Defaults to 0.
        :type z_index: int
        """
        super().__init__(z_index)
        self._children: list[Widget] = []

    def add_child(self, child: Widget) -> None:
        """
        Add a child widget to this container.

        Children are kept sorted by z-index for efficient iteration.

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
        Route an event to child widgets.

        Events are routed in reverse z-order (highest z-index first).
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
            if child.enabled and child.handle_event(event):
                return True
        return False

    def update(self, dt: float) -> None:
        """
        Update all child widgets.

        :param dt: Time elapsed since last frame in milliseconds
        :type dt: float
        """
        for child in self._children:
            child.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """
        Draw all visible child widgets.

        Children are drawn in z-order (lowest z-index first).

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        for child in self._children:
            if child.visible:
                child.draw(surface)

    def tear_down(self) -> None:
        """
        Tear down all children, then this container.

        All children are torn down before the container's own cleanup.
        """
        for child in self._children:
            child.tear_down()
        self._children.clear()
        super().tear_down()


def _get_z_index(widget: Widget) -> int:
    """
    Extract z_index from a widget for sorting.

    :param widget: The widget to get z_index from
    :type widget: Widget
    :returns: The widget's z_index
    :rtype: int
    """
    return widget.z_index
