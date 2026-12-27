"""
Chrono timing system for the game engine.

This system abstracts all timing concerns, hiding the underlying
timing implementation behind a clean interface.

As well as per-frame delta time, Chrono is the authority for optional
fixed-timestep scheduling: it owns the fixed step size and a time-scale
multiplier, and reports how many fixed sub-steps the engine should run
each frame. Fixed stepping is disabled by default (zero sub-steps), so
games that only need frame-rate updates are unaffected.

Chrono also measures how long each phase of a frame takes, and keeps a
rolling record of recent frames.

Classes:
- Chrono: Timing system for delta time, frame limiting, fixed-step
  scheduling, and phase timing
"""

import time
from contextlib import contextmanager
from typing import Callable, Iterator

import pygame

from beatclicker.engine.system import System
from beatclicker.engine.systems.frame_timings import FramePhase, FrameTimings


class Chrono(System):
    """
    Timing system providing delta time measurement and frame limiting.

    Abstracts timing implementation to avoid exposing pygame references
    outside the engine. Time is measured with time.perf_counter();
    pygame.Clock only limits the frame rate, because it reports whole
    milliseconds.

    Phase timing
    ============

    The engine runs each phase of a frame inside measure(). When tick()
    starts the next frame, the finished frame is added to timings, which
    reports the frame rate and the average and worst time per phase. Time
    spent waiting for the frame rate limit is not part of any phase.

    Fixed-timestep scheduling
    =========================

    When enabled via enable_fixed_step(), Chrono reports a fixed number
    of sub-steps per frame — pending_fixed_steps() returns time_scale,
    each advancing the simulation by fixed_dt. This is deterministic
    fast-forward (behavior is independent of frame rate; time_scale
    controls speed), not real-time accumulation. A time_scale of 0
    pauses the simulation while rendering continues. An accumulator-
    based real-time variant could live here later without changing the
    engine loop that consumes pending_fixed_steps().

    :ivar target_fps: Frame rate limit in frames per second (0 = uncapped)
    :vartype target_fps: int
    :ivar timings: Rolling record of recent frames
    :vartype timings: FrameTimings
    :ivar _time_source: Function returning the current time in seconds
    :vartype _time_source: Callable[[], float]
    :ivar _clock: Internal pygame clock, used to limit the frame rate
    :vartype _clock: pygame.time.Clock or None
    :ivar _last_tick: Time of the last tick, in seconds
    :vartype _last_tick: float
    :ivar _phase_times: Seconds spent in each phase of the current frame
    :vartype _phase_times: dict[FramePhase, float]
    :ivar _nested_time: Seconds spent in phases measured inside the one being
                        measured now
    :vartype _nested_time: float
    :ivar _fixed_dt: Fixed sub-step size in seconds, or None if disabled
    :vartype _fixed_dt: float or None
    :ivar _time_scale: Fixed sub-steps to run per frame when enabled
    :vartype _time_scale: int
    """

    def __init__(self, name: str | None = None, target_fps: int = 60,
                 time_source: Callable[[], float] = time.perf_counter) -> None:
        """
        Initialize the chrono system.

        :param name: Human-readable name. Defaults to "Chrono".
        :type name: str or None
        :param target_fps: Frame rate limit in frames per second (0 = uncapped).
                           Defaults to 60.
        :type target_fps: int
        :param time_source: Function returning the current time in seconds.
                            Defaults to time.perf_counter.
        :type time_source: Callable[[], float]
        """
        super().__init__(name)
        self.target_fps: int = target_fps
        self.timings: FrameTimings = FrameTimings()
        self._time_source: Callable[[], float] = time_source
        self._clock: pygame.time.Clock | None = None
        self._last_tick: float = 0.0
        self._phase_times: dict[FramePhase, float] = {}
        self._nested_time: float = 0.0
        self._fixed_dt: float | None = None
        self._time_scale: int = 1

    def _on_set_up(self) -> None:
        """Start the clock."""
        super()._on_set_up()
        self._clock = pygame.time.Clock()
        self._last_tick = self._time_source()

    @property
    def frame_budget(self) -> float | None:
        """
        Time available for each frame's work at the target frame rate.

        :returns: Time in seconds, or None if the frame rate is uncapped
        :rtype: float or None
        """
        if self.target_fps <= 0:
            return None
        return 1.0 / self.target_fps

    def tick(self) -> float:
        """
        Start a new frame, first waiting if needed to hold target_fps.

        Adds the finished frame to timings.

        :returns: Time elapsed since the last tick, in seconds
        :rtype: float
        """
        if self._clock is None:
            return 0.0

        self._clock.tick(self.target_fps)
        now = self._time_source()
        dt = now - self._last_tick
        self._last_tick = now

        # The first tick ends the time spent starting up, not a frame. Nothing
        # has been measured yet, so there is nothing to record.
        if self._phase_times:
            self.timings.add_frame(dt, self._phase_times)
            self._phase_times.clear()

        return dt

    @contextmanager
    def measure(self, phase: FramePhase) -> Iterator[None]:
        """
        Count the time spent in a with block toward a phase of this frame.

        One phase may be measured inside another. The time then counts only
        toward the inner one, so the phases of a frame always add up to its
        whole work time.

        :param phase: The phase to add the time to
        :type phase: FramePhase
        """
        # While this block runs, _nested_time collects the time of blocks
        # inside it. Afterward, this whole block is nested time for the block
        # around it, if there is one.
        outer_nested_time = self._nested_time
        self._nested_time = 0.0
        start = self._time_source()
        try:
            yield
        finally:
            elapsed = self._time_source() - start
            own_time = elapsed - self._nested_time
            self._phase_times[phase] = self._phase_times.get(phase, 0.0) + own_time
            self._nested_time = outer_nested_time + elapsed

    def enable_fixed_step(self, fixed_dt: float) -> None:
        """
        Enable fixed-timestep sub-updates of the given size.

        Until this is called, fixed stepping is disabled and
        pending_fixed_steps() returns 0, so the engine's fixed-update
        phase is a no-op.

        :param fixed_dt: Simulated time each fixed sub-step advances, in
                         seconds (e.g. 1/60)
        :type fixed_dt: float
        :raises ValueError: If fixed_dt is not positive
        """
        if fixed_dt <= 0.0:
            raise ValueError(f"fixed_dt must be positive, got {fixed_dt}")
        self._fixed_dt = fixed_dt

    @property
    def fixed_step_enabled(self) -> bool:
        """Whether fixed-timestep scheduling is active."""
        return self._fixed_dt is not None

    @property
    def fixed_dt(self) -> float:
        """
        The fixed sub-step size in seconds.

        :raises RuntimeError: If fixed stepping has not been enabled
        """
        if self._fixed_dt is None:
            raise RuntimeError("Fixed stepping not enabled; call enable_fixed_step()")
        return self._fixed_dt

    @property
    def time_scale(self) -> int:
        """Fixed sub-steps run per frame (fast-forward multiplier; 0 pauses)."""
        return self._time_scale

    @time_scale.setter
    def time_scale(self, value: int) -> None:
        """
        Set the fast-forward multiplier.

        Clamped to a floor of 0 (a pause); no ceiling is imposed here —
        callers apply their own upper bound as policy.

        :param value: Desired sub-steps per frame
        :type value: int
        """
        self._time_scale = max(0, value)

    def pending_fixed_steps(self) -> int:
        """
        Number of fixed sub-steps the engine should run this frame.

        Zero when fixed stepping is disabled or time_scale is 0.

        :returns: Sub-step count for this frame
        :rtype: int
        """
        if self._fixed_dt is None:
            return 0
        return self._time_scale

    def _on_tear_down(self) -> None:
        """Release timing resources."""
        self._clock = None
        super()._on_tear_down()
