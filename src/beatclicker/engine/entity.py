"""
Base class for game entities within a GameMode.

Entities are the tree-structured objects that live inside a GameMode —
managers, controllers, widget contexts, and any other objects with lifecycle
and behavior. Each entity can own child entities; lifecycle cascades down
the tree. Capability flags (active, updatable) prune update traversal.

Classes:
    Entity: ABC for game entities with lifecycle and tree structure
"""

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, final

from beatclicker.engine.component import Component
from beatclicker.engine.object_state import ObjectState

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Module-level counter for unique entity IDs
_next_entity_id = 0


def _allocate_entity_id() -> int:
    """
    Allocate a unique entity ID.

    :returns: The next available entity ID
    :rtype: int
    """
    global _next_entity_id
    entity_id = _next_entity_id
    _next_entity_id += 1
    return entity_id


class Entity(ABC):
    """
    Abstract base class for game entities within a GameMode.

    Entities form a tree: each entity owns child entities. Lifecycle
    cascades down the tree — set_up() and tear_down() are called on all
    children automatically. Capability flags (active, updatable) control
    whether update() traverses a subtree.

    Template Method Pattern
    =======================

    set_up() and tear_down() are sealed. Override the _on_* hooks instead.

    Lifecycle hook implementations should call super() so every ancestor's
    hook runs: first in _on_set_up(), and last in _on_tear_down(), so
    ancestors set up before and tear down after their subclasses. The base
    hooks are empty, so the call is always safe.

    Components
    ==========

    An entity owns its components and drives their lifecycle:

    - set_up() sets up components in the order they were added, then calls
      _on_set_up(), then sets up children.
    - update() updates components before calling _on_update().
    - tear_down() calls _on_tear_down(), tears down children in reverse,
      then tears down components in reverse.

    A component added before set_up() is set up with the entity. A component
    added during set_up() (for example, from _on_set_up()) or afterward is set
    up immediately.

    Capability Flags
    ================

    :ivar active: When False, update() skips this entity and its entire
                  subtree.
    :vartype active: bool
    :ivar updatable: When False, this entity's components and _on_update()
                     are not updated. Children may still be updated if active
                     is True.
    :vartype updatable: bool

    Instance Variables
    ==================

    :ivar entity_name: Human-readable name for this entity (editable)
    :vartype entity_name: str
    :ivar _entity_id: Unique identifier assigned at creation
    :vartype _entity_id: int
    :ivar _children: Child entities owned by this entity
    :vartype _children: list[Entity]
    :ivar _components: Components owned by this entity
    :vartype _components: list[Component]
    :ivar _state: Lifecycle state (read-only via property)
    :vartype _state: ObjectState
    :ivar _setting_up: True while set_up() is running
    :vartype _setting_up: bool
    """

    def __init__(
        self,
        name: str | None = None,
        active: bool = True,
        updatable: bool = True,
    ) -> None:
        """
        Initialize the entity.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :param active: Whether this entity participates in update traversal.
                       Defaults to True.
        :type active: bool
        :param updatable: Whether this entity's components and _on_update()
                          are updated. Defaults to True.
        :type updatable: bool
        """
        self._entity_id: int = _allocate_entity_id()
        self.entity_name: str = name if name is not None else self.__class__.__name__
        self.active: bool = active
        self.updatable: bool = updatable
        self._children: list["Entity"] = []
        self._components: list[Component] = []
        self._state: ObjectState = ObjectState.CREATED
        self._setting_up: bool = False

    @property
    def entity_id(self) -> int:
        """
        Unique identifier for this entity (read-only).

        :returns: The entity's unique ID
        :rtype: int
        """
        return self._entity_id

    @property
    def state(self) -> ObjectState:
        """
        Get the entity's lifecycle state.

        :returns: The current state
        :rtype: ObjectState
        """
        return self._state

    def add_child(self, entity: "Entity") -> None:
        """
        Add a child entity to this entity, which takes ownership of it.

        If this entity is already set up, the child is set up immediately.
        Otherwise it is set up when this entity is. Either way, it is torn down
        with this entity.

        :param entity: The child entity to add
        :type entity: Entity
        """
        self._children.append(entity)
        # While this entity is setting up, set_up() has yet to reach the child
        if self._state is ObjectState.READY:
            entity.set_up()

    def add_component(self, component: Component) -> None:
        """
        Add a component to this entity, which takes ownership of it.

        If this entity is set up or is setting up, the component is set up
        immediately. Otherwise it is set up when this entity is.

        :param component: The component to add
        :type component: Component
        """
        self._components.append(component)
        if self._setting_up or self._state is ObjectState.READY:
            component.set_up()

    @final
    def set_up(self) -> None:
        """
        Acquire resources and initialize this entity and its subtree.

        Sealed. Override _on_set_up() to perform entity-specific initialization.
        Sets up components, calls _on_set_up(), then sets up all children.
        """
        self._setting_up = True

        # Only components added before set_up() are set up here. Components
        # added from _on_set_up() are set up by add_component() as they are
        # added, because _setting_up is already True.
        for component in list(self._components):
            component.set_up()

        self._on_set_up()

        for child in self._children:
            child.set_up()

        self._setting_up = False
        self._state = ObjectState.READY

    def _on_set_up(self) -> None:
        """
        Entity-specific initialization hook.

        Override to acquire resources, subscribe to events, or initialize
        state that requires access to other entities or systems.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        Skips this entity and its subtree if active is False. If updatable,
        updates components and calls _on_update(). Then recurses into
        children.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        if not self.active:
            return

        if self.updatable:
            for component in self._components:
                component.update(dt)
            self._on_update(dt)

        for child in self._children:
            child.update(dt)

    def _on_update(self, dt: float) -> None:
        """
        Entity-specific update hook.

        Override to perform per-frame logic.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        pass

    def fixed_update(self, dt: float) -> None:
        """
        Perform fixed-timestep simulation logic.

        Mirrors update(): skips this entity and its subtree if active
        is False, calls _on_fixed_update() if updatable, then recurses
        into children. Runs zero or more times per frame, always with
        the same dt, as scheduled by Chrono — use it for logic that
        must be independent of frame rate (physics, deterministic
        simulation). Presentation logic belongs in _on_update().

        :param dt: Simulated time this sub-step advances, in seconds
        :type dt: float
        """
        if not self.active:
            return

        if self.updatable:
            self._on_fixed_update(dt)

        for child in self._children:
            child.fixed_update(dt)

    def _on_fixed_update(self, dt: float) -> None:
        """
        Entity-specific fixed-timestep hook.

        Override to perform simulation logic that must advance in fixed
        increments regardless of frame rate.

        :param dt: Simulated time this sub-step advances, in seconds
        :type dt: float
        """
        pass

    def handle_event(self, event: object) -> bool:
        """
        Process an input event.

        Skips this entity and its subtree if active is False.
        Calls _on_handle_event(), then propagates to children until consumed.

        :param event: The event to handle
        :type event: object
        :returns: True if the event was consumed, False otherwise
        :rtype: bool
        """
        if not self.active:
            return False

        if self._on_handle_event(event):
            return True

        for child in self._children:
            if child.handle_event(event):
                return True

        return False

    def _on_handle_event(self, event: object) -> bool:
        """
        Entity-specific event handling hook.

        Override to process input events. Return True to consume the event
        and stop propagation to children.

        :param event: The event to handle
        :type event: object
        :returns: True if consumed, False otherwise
        :rtype: bool
        """
        return False

    @final
    def tear_down(self) -> None:
        """
        Release resources before destruction.

        Sealed. Override _on_tear_down() for entity-specific cleanup.
        Calls _on_tear_down(), tears down all children in reverse order,
        then tears down all components in reverse order.
        """
        self._on_tear_down()

        for child in reversed(self._children):
            child.tear_down()
        self._children.clear()

        # Reverse order lets a component depend on components added before it
        for component in reversed(self._components):
            component.tear_down()
        self._components.clear()

        self._state = ObjectState.DESTROYED

    def _on_tear_down(self) -> None:
        """
        Entity-specific teardown hook.

        Override to release resources, unsubscribe from events, or save
        state before destruction. Children and components are torn down
        automatically after this hook returns.
        """
        pass

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}"
            f"(id={self._entity_id}, name={self.entity_name!r})"
        )
