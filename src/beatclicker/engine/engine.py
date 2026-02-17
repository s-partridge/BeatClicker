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

import pygame

from beatclicker.engine.system import System
from beatclicker.engine.actor import Actor
from beatclicker.engine.systems.chrono import Chrono
from beatclicker.engine.systems.event_dispatcher import EventDispatcher


class Engine:
    """
    Main game engine that manages systems, actors, and the game loop.

    The Engine maintains two registries: systems (infrastructure) and actors
    (game entities), both keyed by unique ID. It runs the main loop, calling
    lifecycle hooks on registered components in the appropriate order.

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
    :ivar _systems: Registry of systems by ID
    :vartype _systems: dict[int, System]
    :ivar _actors: Registry of actors by ID
    :vartype _actors: dict[int, Actor]
    :ivar chrono: Timing system for delta time and frame limiting
    :vartype chrono: Chrono
    :ivar event_dispatcher: Pub/sub event system for decoupled communication
    :vartype event_dispatcher: EventDispatcher
    """

    def __init__(self) -> None:
        """
        Initialize the engine with empty registries.

        Creates and registers the Chrono timing system and EventDispatcher.
        No resources are acquired - call set_up() before run().
        """
        self.running: bool = False
        self._systems: dict[int, System] = {}
        self._actors: dict[int, Actor] = {}
        self._hook_subscribers: dict[str, list[int]] = {
            "set_up": [],
            "update": [],
            "render": [],
            "handle_event": [],
            "tear_down": [],
        }

        # Create and register Chrono timing system
        self.chrono = Chrono()
        self.register_system(self.chrono)

        # Create and register EventDispatcher
        self.event_dispatcher = EventDispatcher()
        self.register_system(self.event_dispatcher)

    def register_system(self, system: System) -> None:
        """
        Register a system with the engine.

        Subscribes the system to hooks declared by get_hooks(). Does not
        call set_up() - that happens when Engine.set_up() is called.

        :param system: The system to register
        :type system: System
        :raises ValueError: If a system with this ID is already registered
        """
        if system.system_id in self._systems:
            raise ValueError(f"System with ID {system.system_id} already registered")
        self._systems[system.system_id] = system

        for hook in system.get_hooks():
            if hook in self._hook_subscribers:
                self._hook_subscribers[hook].append(system.system_id)

    def register_actor(self, actor: Actor, immediate: bool = True) -> None:
        """
        Register an actor with the engine.

        If immediate is True, the actor's set_up() hook is called immediately after registration.
        If immediate is false, only register the actor. set_up

        Set immediate to `False` for actors registrered during game initialization.
        Actors loaded while the game is running should be registered with `immediate = True`.

        :param actor: The actor to register
        :type actor: Actor
        :param defer: If true, delay set_up call
        :type actor: bool
        :raises ValueError: If an actor with this ID is already registered
        """
        if actor.actor_id in self._actors:
            raise ValueError(f"Actor with ID {actor.actor_id} already registered")
        self._actors[actor.actor_id] = actor

        if not immediate:
            actor.set_up()

    def set_up(self) -> None:
        """
        Initialize all registered systems.

        Calls set_up() on all systems that subscribed to the set_up hook,
        in registration order. Then calls set_up() on all actorr that have not yet been initialized.
        Called internally immediately before first update.
        """
        for system_id in self._hook_subscribers["set_up"]:
            self._systems[system_id].set_up()

        for actor in self._actors.values():
            if not actor.initialized:
                actor.set_up()

    def get_system_by_id(self, system_id: int) -> System:
        """
        Retrieve a registered system by its unique ID.

        :param system_id: The unique ID of the system
        :type system_id: int
        :returns: The registered system
        :rtype: System
        :raises KeyError: If no system with that ID is registered
        """
        if system_id not in self._systems:
            raise KeyError(f"No system with ID {system_id} registered")
        return self._systems[system_id]

    def get_actor_by_id(self, actor_id: int) -> Actor:
        """
        Retrieve a registered actor by its unique ID.

        :param actor_id: The unique ID of the actor
        :type actor_id: int
        :returns: The registered actor
        :rtype: Actor
        :raises KeyError: If no actor with that ID is registered
        """
        if actor_id not in self._actors:
            raise KeyError(f"No actor with ID {actor_id} registered")
        return self._actors[actor_id]

    def get_system_by_name(self, name: str) -> System:
        """
        Retrieve a registered system by name.

        If multiple systems share the same name, returns the first match.

        :param name: The name of the system
        :type name: str
        :returns: The registered system
        :rtype: System
        :raises KeyError: If no system with that name is registered
        """
        for system in self._systems.values():
            if system.system_name == name:
                return system
        raise KeyError(f"No system with name {name!r} registered")

    def get_actor_by_name(self, name: str) -> Actor:
        """
        Retrieve a registered actor by name.

        If multiple actors share the same name, returns the first match.

        :param name: The name of the actor
        :type name: str
        :returns: The registered actor
        :rtype: Actor
        :raises KeyError: If no actor with that name is registered
        """
        for actor in self._actors.values():
            if actor.actor_name == name:
                return actor
        raise KeyError(f"No actor with name {name!r} registered")

    def get_systems_by_type(self, system_type: type) -> list[System]:
        """
        Retrieve all registered systems of a given type.

        :param system_type: The type of systems to retrieve
        :type system_type: type
        :returns: List of matching systems (empty if none found)
        :rtype: list[System]
        """
        return [s for s in self._systems.values() if isinstance(s, system_type)]

    def get_actors_by_type(self, actor_type: type) -> list[Actor]:
        """
        Retrieve all registered actors of a given type.

        :param actor_type: The type of actors to retrieve
        :type actor_type: type
        :returns: List of matching actors (empty if none found)
        :rtype: list[Actor]
        """
        return [a for a in self._actors.values() if isinstance(a, actor_type)]

    def run(self) -> None:
        """
        Start the main game loop.

        Calls set_up() on all systems first, then runs the loop.
        The loop continues until self.running is set to False (typically via
        a QUIT event). Each iteration calls _handle_events(), _update(dt),
        and _render() in sequence. After the loop exits, tear_down() is called.
        """
        self.set_up()
        self.running = True

        while self.running:
            dt = self.chrono.tick(60)  # Delta time in milliseconds
            self._handle_events()
            self._update(dt)
            self._render()

        self.tear_down()

    def tear_down(self) -> None:
        """
        Release all resources for systems and actors.

        Calls tear_down() on all actors first, then subscribed systems,
        in reverse registration order.
        """
        # Tear down actors first (game logic), then systems (infrastructure)
        for actor in reversed(list(self._actors.values())):
            actor.tear_down()

        for system_id in reversed(self._hook_subscribers["tear_down"]):
            self._systems[system_id].tear_down()

    def shutdown(self) -> None:
        """Signal the engine to stop."""
        self.running = False

    def _handle_events(self) -> None:
        """
        Poll and distribute pygame events.

        QUIT events stop the main loop. Other events are passed to subscribed
        systems first, then actors. The first handler returning True consumes
        the event.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            # Distribute to subscribed systems first
            consumed = False
            for system_id in self._hook_subscribers["handle_event"]:
                if self._systems[system_id].handle_event(event):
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
        Run the update phase for subscribed systems and all actors.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        for system_id in self._hook_subscribers["update"]:
            self._systems[system_id].update(dt)

        for actor in self._actors.values():
            actor.update(dt)

    def _render(self) -> None:
        """
        Run the render phase for subscribed systems.

        Actors do not render directly; their visual representation is handled
        by widgets managed through WindowSystem.
        """
        for system_id in self._hook_subscribers["render"]:
            self._systems[system_id].render()


# Module-level singleton
engine = Engine()
