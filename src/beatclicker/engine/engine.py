"""
Core engine class that runs the main game loop.

The Engine maintains two registries (systems and actors) and orchestrates the
main loop: handle_events → update → render. It is fully agnostic—it makes no
assumptions about what systems or actors are registered.

Classes:
    Engine: Main loop runner with system and actor registries

Entry Point:
    engine: Module-level Engine singleton
"""

from typing import TypeVar

import pygame

from beatclicker.engine.system import System
from beatclicker.engine.actor import Actor

T = TypeVar("T", bound=System)
U = TypeVar("U", bound=Actor)


class Engine:
    """
    Main game engine that manages systems, actors, and the game loop.

    The Engine maintains two registries: systems (infrastructure) and actors
    (game entities). It runs the main loop, calling lifecycle hooks on
    registered components in the appropriate order.

    Any game should only ever have one Engine. Use the module-level `engine`
    singleton rather than instantiating this class directly.

    Main Loop Order
    ===============

    1. handle_events: Poll pygame events, distribute to systems then actors
    2. update: Call update(dt) on all systems, then all actors
    3. render: Call render() on all systems

    Instance Variables
    ==================

    :ivar running: Whether the main loop is currently running
    :vartype running: bool
    :ivar _systems: Registry of systems by type
    :vartype _systems: dict[type[System], System]
    :ivar _actors: Registry of actors by type
    :vartype _actors: dict[type[Actor], Actor]
    :ivar _clock: Pygame clock for frame timing
    :vartype _clock: pygame.time.Clock or None
    """

    def __init__(self) -> None:
        """
        Initialize the engine with empty registries.
        """
        self.running: bool = False
        self._systems: dict[type[System], System] = {}
        self._actors: dict[type[Actor], Actor] = {}
        self._clock: pygame.time.Clock | None = None

    def register_system(self, system: System) -> None:
        """
        Register a system with the engine.

        The system's set_up() hook is called after registration.

        :param system: The system to register
        :type system: System
        :raises TypeError: If a system of the same type is already registered
        """
        system_type = type(system)
        if system_type in self._systems:
            raise TypeError(f"System of type {system_type.__name__} already registered")
        self._systems[system_type] = system
        system.set_up()

    def register_actor(self, actor: Actor) -> None:
        """
        Register an actor with the engine.

        The actor's set_up() hook is called after registration.

        :param actor: The actor to register
        :type actor: Actor
        :raises TypeError: If an actor of the same type is already registered
        """
        actor_type = type(actor)
        if actor_type in self._actors:
            raise TypeError(f"Actor of type {actor_type.__name__} already registered")
        self._actors[actor_type] = actor
        actor.set_up()

    def get_system(self, system_type: type[T]) -> T:
        """
        Retrieve a registered system by type.

        :param system_type: The type of system to retrieve
        :type system_type: type[T]
        :returns: The registered system
        :rtype: T
        :raises KeyError: If no system of that type is registered
        """
        if system_type not in self._systems:
            raise KeyError(f"No system of type {system_type.__name__} registered")
        return self._systems[system_type]  # type: ignore[return-value]

    def get_actor(self, actor_type: type[U]) -> U:
        """
        Retrieve a registered actor by type.

        :param actor_type: The type of actor to retrieve
        :type actor_type: type[U]
        :returns: The registered actor
        :rtype: U
        :raises KeyError: If no actor of that type is registered
        """
        if actor_type not in self._actors:
            raise KeyError(f"No actor of type {actor_type.__name__} registered")
        return self._actors[actor_type]  # type: ignore[return-value]

    def run(self) -> None:
        """
        Start the main game loop.

        The loop continues until self.running is set to False (typically via
        a QUIT event). Each iteration calls _handle_events(), _update(dt),
        and _render() in sequence.
        """
        self._clock = pygame.time.Clock()
        self.running = True

        while self.running:
            dt = self._clock.tick(60) / 1000.0  # Delta time in seconds
            self._handle_events()
            self._update(dt)
            self._render()

    def shutdown(self) -> None:
        """
        Shut down the engine and all registered components.

        Calls tear_down() on all actors first, then all systems, in reverse
        registration order.
        """
        self.running = False

        # Tear down actors first (game logic), then systems (infrastructure)
        for actor in reversed(list(self._actors.values())):
            actor.tear_down()

        for system in reversed(list(self._systems.values())):
            system.tear_down()

    def _handle_events(self) -> None:
        """
        Poll and distribute pygame events.

        QUIT events stop the main loop. Other events are passed to systems
        first, then actors. The first handler returning True consumes the
        event.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            # Distribute to systems first
            consumed = False
            for system in self._systems.values():
                if system.handle_event(event):
                    consumed = True
                    break

            # If not consumed, distribute to actors
            # Note: Actors don't have handle_event in the current design,
            # but we check anyway for future flexibility
            if not consumed:
                for actor in self._actors.values():
                    if hasattr(actor, "handle_event"):
                        if actor.handle_event(event):
                            break

    def _update(self, dt: float) -> None:
        """
        Run the update phase for all systems and actors.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        for system in self._systems.values():
            system.update(dt)

        for actor in self._actors.values():
            actor.update(dt)

    def _render(self) -> None:
        """
        Run the render phase for all systems.

        Actors do not render directly; their visual representation is handled
        by widgets managed through UISystem.
        """
        for system in self._systems.values():
            system.render()


# Module-level singleton
engine = Engine()
