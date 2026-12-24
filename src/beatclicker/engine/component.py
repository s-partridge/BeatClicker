"""
Base class for composable functionality components.

Components are reusable pieces of functionality owned by other objects. They
follow composition over inheritance: an element "has a" Broadcaster, not "is a"
Broadcaster.

This is NOT Entity-Component-System (ECS). In ECS, components are pure data
and systems provide all behavior. Here, components are self-contained objects
with both data and behavior, owned by other objects.

A component does not know its owner. Elements, systems, and other components
can all own components, so there is no single owner type. A component receives
whatever it needs (a sibling component, a system) when it is created, and its
owner drives its lifecycle.

Classes:
    Component: Base class for composable functionality
"""

from typing import final

from beatclicker.engine.object_state import ObjectState


class Component:
    """
    Base class for composable functionality components.

    The owner calls set_up() once the component is added and the owner is set
    up, update() each frame, and tear_down() before the owner is destroyed.

    Template Method Pattern
    =======================

    set_up() and tear_down() are sealed and track the component's state.
    Override _on_set_up() and _on_tear_down() for component-specific
    initialization and cleanup.

    Hook implementations should call super() so every ancestor's hook runs:
    first in _on_set_up(), and last in _on_tear_down(), so ancestors set up
    before and tear down after their subclasses. The base hooks are empty,
    so the call is always safe.

    update() is a direct override; there is no base-class behavior to protect.

    Subclasses that define __init__ must call super().__init__().

    Instance Variables
    ==================

    :ivar _state: Lifecycle state (read-only via property)
    :vartype _state: ObjectState
    """

    def __init__(self) -> None:
        """
        Initialize the component in the CREATED state.
        """
        self._state: ObjectState = ObjectState.CREATED

    @property
    def state(self) -> ObjectState:
        """
        Get the component's lifecycle state.

        :returns: The current state
        :rtype: ObjectState
        """
        return self._state

    @final
    def set_up(self) -> None:
        """
        Initialize the component and mark it READY.

        Sealed. Override _on_set_up() for component-specific initialization.
        """
        self._on_set_up()
        self._state = ObjectState.READY

    def _on_set_up(self) -> None:
        """
        Component-specific initialization hook.

        Override to acquire resources or subscribe to events.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Perform per-frame logic.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        pass

    @final
    def tear_down(self) -> None:
        """
        Release resources and mark the component DESTROYED.

        Sealed. Override _on_tear_down() for component-specific cleanup.
        """
        self._on_tear_down()
        self._state = ObjectState.DESTROYED

    def _on_tear_down(self) -> None:
        """
        Component-specific cleanup hook.

        Override to release resources or unsubscribe from events.
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(state={self._state.name})"
