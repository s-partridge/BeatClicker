"""
Base class for engine infrastructure components.

Systems are reusable building blocks that could work in any game. They handle
infrastructure concerns: window management, audio playback, file I/O, etc.
Systems register with the Engine and respond to lifecycle hooks.

Classes:
    System: ABC for engine systems with lifecycle hooks
"""

from abc import ABC
from typing import Any

# Module-level counter for unique system IDs
_next_system_id = 0


def _allocate_system_id() -> int:
    """
    Allocate a unique system ID.

    :returns: The next available system ID
    :rtype: int
    """
    global _next_system_id
    system_id = _next_system_id
    _next_system_id += 1
    return system_id


class System(ABC):
    """
    Abstract base class for engine systems.

    Systems are infrastructure components that provide services to the game.
    Each system has a unique ID assigned at creation and an editable name.
    Systems implement only the lifecycle hooks they need; the Engine calls
    what's implemented.

    Lifecycle Hooks
    ===============

    :ivar set_up: Called once after registration with Engine
    :ivar update: Called each frame with delta time
    :ivar render: Called each frame after update
    :ivar handle_event: Called for each event; return True if consumed
    :ivar tear_down: Called once before Engine shutdown

    Instance Variables
    ==================

    :ivar system_name: Human-readable name for this system (editable)
    :vartype system_name: str
    :ivar _system_id: Unique identifier assigned at creation (read-only via property)
    :vartype _system_id: int
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize the system.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        self._system_id: int = _allocate_system_id()
        self.system_name: str = name if name is not None else self.__class__.__name__

    @property
    def system_id(self) -> int:
        """
        Unique identifier for this system (read-only).

        :returns: The system's unique ID
        :rtype: int
        """
        return self._system_id

    def set_up(self) -> None:
        """
        Perform initialization after registration with the Engine.

        Override to perform initialization that requires access to other
        systems or the Engine. Called once after registration.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        pass

    def render(self) -> None:
        """
        Perform per-frame rendering operations.

        Called each frame after update.
        """
        pass

    def handle_event(self, event: Any) -> bool:
        """
        Process an input event.

        :param event: The event to handle (typically a pygame event)
        :type event: Any
        :returns: True if this system consumed the event, False otherwise.
            When True is returned, no further systems or actors receive
            the event.
        :rtype: bool
        """
        return False

    def tear_down(self) -> None:
        """
        Release resources before Engine shutdown.

        Override to release resources, close connections, etc.
        Called once before the Engine shuts down.
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self._system_id}, name={self.system_name!r})"
