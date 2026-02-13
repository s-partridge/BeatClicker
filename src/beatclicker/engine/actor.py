"""
Base class for game entities with behavior.

Actors are the "people" in the game world—entities that have responsibilities
and make decisions within their domain. They are game-specific, unlike Systems
which are reusable infrastructure. Actors function as MVC Controllers.

Classes:
    Actor: ABC for game entity actors with lifecycle hooks
"""

from abc import ABC

# Module-level counter for unique actor IDs
_next_actor_id = 0


def _allocate_actor_id() -> int:
    """
    Allocate a unique actor ID.

    :returns: The next available actor ID
    :rtype: int
    """
    global _next_actor_id
    actor_id = _next_actor_id
    _next_actor_id += 1
    return actor_id


class Actor(ABC):
    """
    Abstract base class for game entity actors.

    Actors are game-specific entities with behavior—the MVC Controllers of
    the game. Each actor has a unique ID assigned at creation and an
    editable name. Actors implement only the lifecycle hooks they need.

    Unlike Systems, Actors do not have render() or handle_event() hooks.
    Rendering is handled by Widgets via UISystem. Event handling is routed
    through PlayerController which coordinates with other actors.

    Lifecycle Hooks
    ===============

    :ivar set_up: Called once after registration with Engine
    :ivar update: Called each frame with delta time
    :ivar tear_down: Called once before Engine shutdown

    Instance Variables
    ==================

    :ivar actor_name: Human-readable name for this actor (editable)
    :vartype actor_name: str
    :ivar _actor_id: Unique identifier assigned at creation (read-only via property)
    :vartype _actor_id: int
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize the actor.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        self._actor_id: int = _allocate_actor_id()
        self.actor_name: str = name if name is not None else self.__class__.__name__

    @property
    def actor_id(self) -> int:
        """
        Unique identifier for this actor (read-only).

        :returns: The actor's unique ID
        :rtype: int
        """
        return self._actor_id

    def set_up(self) -> None:
        """
        Perform initialization after registration with the Engine.

        Override to perform initialization that requires access to other
        actors, systems, or the Engine. Called once after registration.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        pass

    def tear_down(self) -> None:
        """
        Release resources before Engine shutdown.

        Override to release resources, save state, etc.
        Called once before the Engine shuts down.
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self._actor_id}, name={self.actor_name!r})"
