"""
Chrono timing system for the game engine.

This system abstracts all timing concerns, hiding the underlying
timing implementation (currently pygame.Clock) behind a clean interface.

Classes:
- Chrono: Timing system for delta time and frame limiting
"""

import pygame

from beatclicker.engine.system import System


class Chrono(System):
    """
    Timing system providing delta time measurement and frame limiting.

    Abstracts timing implementation to avoid exposing pygame references
    outside the engine. Currently uses pygame.Clock internally.

    TODO: Consider replacing pygame.Clock with time.perf_counter() for
    higher precision timing (pygame returns int milliseconds, losing
    sub-millisecond precision critical for rhythm games).

    :ivar _clock: Internal pygame clock
    :vartype _clock: pygame.time.Clock
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize the chrono system.

        :param name: Human-readable name. Defaults to "Chrono".
        :type name: str or None
        """
        super().__init__(name)
        self._clock: pygame.time.Clock | None = None

    def get_hooks(self) -> list[str]:
        """Return the list of hooks this system implements."""
        return ["set_up", "tear_down"]

    def set_up(self) -> None:
        """Initialize the pygame clock."""
        self._clock = pygame.time.Clock()

    def tick(self, target_fps: int = 0) -> float:
        """
        Advance one frame, optionally limiting to target FPS.

        Returns the time elapsed since the last tick in seconds (float).
        If target_fps > 0, sleeps to limit frame rate.

        :param target_fps: Target frames per second (0 = uncapped). Defaults to 0.
        :type target_fps: int
        :returns: Delta time in seconds
        :rtype: float
        """
        if self._clock is None:
            return 0.0

        # pygame.Clock.tick() returns int milliseconds - cast to float for precision
        dt_ms = float(self._clock.tick(target_fps))
        return dt_ms / 1000.0

    def tear_down(self) -> None:
        """Release timing resources."""
        self._clock = None
