"""
Base class for game scenes that own and drive Entities.

A GameMode represents a distinct phase of the game — gameplay, main menu,
pause screen, etc. It owns a collection of Entities and drives their
update/event lifecycle. Switching modes tears down one set of entities
and sets up the next.

Classes:
    GameMode: ABC for game scenes with entity management and lifecycle
"""

from abc import ABC
from typing import final

from beatclicker.engine.entity import Entity


class GameMode(ABC):
    """
    Abstract base class for game scenes.

    GameMode owns a list of top-level Entities and drives their update
    and event lifecycle. enter() calls _on_enter() and sets up all entities.
    exit() calls _on_exit() and tears down all entities.

    Template Method Pattern
    =======================

    enter() and exit() are sealed. Override _on_enter() to create and
    register entities, and _on_exit() for any pre-teardown cleanup.

    Hook implementations should call super() so every ancestor's hook runs:
    first in _on_enter(), and last in _on_exit(). The base hooks are empty,
    so the call is always safe.

    Instance Variables
    ==================

    :ivar _entities: Top-level entities owned by this mode
    :vartype _entities: list[Entity]
    """

    def __init__(self) -> None:
        """
        Initialize the game mode with an empty entity list.
        """
        self._entities: list[Entity] = []

    def register_entity(self, entity: Entity) -> None:
        """
        Register a top-level entity with this game mode.

        Call this from _on_enter() to add entities that will participate
        in the update/render/event cycle.

        :param entity: The entity to register
        :type entity: Entity
        """
        self._entities.append(entity)

    @final
    def enter(self) -> None:
        """
        Activate this game mode.

        Sealed. Calls _on_enter() (which should register entities via
        register_entity()), then calls set_up() on all registered entities.
        """
        self._on_enter()
        for entity in self._entities:
            entity.set_up()

    def _on_enter(self) -> None:
        """
        Game mode activation hook.

        Override to create and register entities via register_entity().
        Called before entities are set up.
        """
        pass

    @final
    def exit(self) -> None:
        """
        Deactivate this game mode.

        Sealed. Calls _on_exit() for pre-teardown cleanup, then tears down
        all registered entities in reverse order.
        """
        self._on_exit()
        for entity in reversed(self._entities):
            entity.tear_down()
        self._entities.clear()

    def _on_exit(self) -> None:
        """
        Game mode deactivation hook.

        Override to perform cleanup before entities are torn down — such as
        saving state or cancelling pending operations.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Update all registered entities.

        Traverses the entity list and calls update(dt) on each. The
        active/updatable flags on each entity control traversal.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        for entity in self._entities:
            entity.update(dt)

    def fixed_update(self, dt: float) -> None:
        """
        Run one fixed-timestep sub-step on all registered entities.

        Traverses the entity list and calls fixed_update(dt) on each.
        Called zero or more times per frame by the engine, as scheduled
        by Chrono.

        :param dt: Simulated time this sub-step advances, in seconds
        :type dt: float
        """
        for entity in self._entities:
            entity.fixed_update(dt)

    def handle_event(self, event: object) -> bool:
        """
        Distribute an event to registered entities.

        Routes the event through entities in reverse registration order
        (last registered = highest priority). Stops at the first consumer.

        :param event: The event to handle
        :type event: object
        :returns: True if an entity consumed the event, False otherwise
        :rtype: bool
        """
        for entity in reversed(self._entities):
            if entity.handle_event(event):
                return True
        return False

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(entities={len(self._entities)})"
