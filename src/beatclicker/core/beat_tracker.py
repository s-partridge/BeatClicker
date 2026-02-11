"""
Beat tracking and timing evaluation for BeatClicker.

This module provides the central timing authority that manages tempo,
tracks beat progress, and evaluates click timing.

Classes:
- ClickResult: Enum representing click timing evaluation results
- BeatTracker: Central timing authority
"""

from enum import Enum, auto
from typing import Callable, List, Tuple


class ClickResult(Enum):
    """
    Result of evaluating a click against the current beat timing.

    :cvar PERFECT: Click within the perfect window around beat center
    :cvar GOOD: Click within the timing window but outside perfect
    :cvar EARLY: Click before the timing window opened
    :cvar LATE: Click after the timing window closed
    :cvar BLOCKED: Click rejected because a click already occurred this beat
    """

    PERFECT = auto()
    GOOD = auto()
    EARLY = auto()
    LATE = auto()
    BLOCKED = auto()


# Default timing window sizes (milliseconds from beat center)
PERFECT_WINDOW_MS = 50
EARLY_WINDOW_MS = 150  # Wider window before the beat
LATE_WINDOW_MS = 50    # Narrower window after the beat


class BeatTracker:
    """
    Central timing authority managing tempo and beat evaluation.

    The beat "lands" when the marker crosses the center (phase 0.5).
    The timing window is asymmetric: wider before the beat, narrower after.
    The beat "resolves" when the timing window closes, determining whether
    to award idle notes.

    :ivar bpm: Beats per minute
    :vartype bpm: float
    :ivar beat_duration_ms: Duration of one beat in milliseconds
    :vartype beat_duration_ms: float
    :ivar elapsed_ms: Elapsed time within the current beat
    :vartype elapsed_ms: float
    :ivar offset_ms: Calibration offset applied to click evaluation
    :vartype offset_ms: float
    :ivar beat_count: Total number of completed beats
    :vartype beat_count: int
    :ivar had_successful_click: Whether a successful click occurred this beat
    :vartype had_successful_click: bool
    :ivar had_wrong_click: Whether a wrong click occurred this beat
    :vartype had_wrong_click: bool
    :ivar beat_resolved: Whether the current beat's timing window has closed
    :vartype beat_resolved: bool
    :ivar resolve_listeners: Callbacks invoked when a beat resolves
    :vartype resolve_listeners: List[Callable[[int, bool, bool], None]]
    """

    def __init__(self, bpm: float = 120.0,
                 perfect_window_ms: int = PERFECT_WINDOW_MS,
                 early_window_ms: int = EARLY_WINDOW_MS,
                 late_window_ms: int = LATE_WINDOW_MS,
                 offset_ms: float = 0.0) -> None:
        """
        Initialize the beat tracker.

        :param bpm: Beats per minute. Defaults to 120.
        :type bpm: float
        :param perfect_window_ms: Perfect timing window in ms. Defaults to 50.
        :type perfect_window_ms: int
        :param early_window_ms: Window before beat center in ms. Defaults to 150.
        :type early_window_ms: int
        :param late_window_ms: Window after beat center in ms. Defaults to 50.
        :type late_window_ms: int
        :param offset_ms: Calibration offset in ms. Defaults to 0.
        :type offset_ms: float
        """
        self.bpm = bpm
        self.beat_duration_ms = 60000.0 / bpm
        self.elapsed_ms = 0.0
        self.offset_ms = offset_ms
        self.beat_count = 0

        # Timing windows
        self.perfect_window_ms = perfect_window_ms
        self.early_window_ms = early_window_ms
        self.late_window_ms = late_window_ms

        # Beat state
        self.had_successful_click = False
        self.had_wrong_click = False
        self.beat_resolved = False

        # Listeners: callback(beat_count, had_successful_click, had_wrong_click)
        self.resolve_listeners: List[Callable[[int, bool, bool], None]] = []

    def set_bpm(self, bpm: float) -> None:
        """
        Change the tempo.

        :param bpm: New beats per minute
        :type bpm: float
        """
        self.bpm = bpm
        self.beat_duration_ms = 60000.0 / bpm

    def get_bpm(self) -> float:
        """
        Return the current tempo.

        :returns: Beats per minute
        :rtype: float
        """
        return self.bpm

    def set_offset(self, offset_ms: float) -> None:
        """
        Set the calibration offset.

        :param offset_ms: Calibration offset in milliseconds
        :type offset_ms: float
        """
        self.offset_ms = offset_ms

    def get_offset(self) -> float:
        """
        Return the current calibration offset.

        :returns: Calibration offset in milliseconds
        :rtype: float
        """
        return self.offset_ms

    def get_beat_phase(self) -> float:
        """
        Return the current position within the beat as a value from 0.0 to 1.0.

        :returns: Beat phase (0.0 = beat start, 0.5 = center, 1.0 = beat end)
        :rtype: float
        """
        return self.elapsed_ms / self.beat_duration_ms

    def get_beat_center_ms(self) -> float:
        """
        Return the beat center time in milliseconds (including offset).

        :returns: Beat center time
        :rtype: float
        """
        return (self.beat_duration_ms / 2.0) + self.offset_ms

    def get_window_bounds(self) -> Tuple[float, float]:
        """
        Return the timing window boundaries in milliseconds.

        :returns: Tuple of (window_start, window_end) in ms
        :rtype: Tuple[float, float]
        """
        center = self.get_beat_center_ms()
        return (center - self.early_window_ms, center + self.late_window_ms)

    def register_resolve_listener(self, callback: Callable[[int, bool, bool], None]) -> None:
        """
        Register a callback for when a beat resolves.

        The callback receives (beat_count, had_successful_click, had_wrong_click).

        :param callback: Function to call when beat resolves
        :type callback: Callable[[int, bool, bool], None]
        """
        self.resolve_listeners.append(callback)

    def update(self, dt_ms: int) -> None:
        """
        Advance time and check for beat events.

        Fires the resolve event when the timing window closes.
        Resets beat state when the beat cycle completes.

        :param dt_ms: Elapsed time in milliseconds since last update
        :type dt_ms: int
        """
        old_elapsed = self.elapsed_ms
        self.elapsed_ms += dt_ms

        # Calculate window end time
        center = self.get_beat_center_ms()
        window_end = center + self.late_window_ms

        # Check if we crossed the window end (beat resolves)
        if not self.beat_resolved and old_elapsed < window_end <= self.elapsed_ms:
            self.beat_resolved = True
            self._fire_resolve_event()

        # Check if beat cycle completed (wrap around)
        while self.elapsed_ms >= self.beat_duration_ms:
            self.elapsed_ms -= self.beat_duration_ms
            self.beat_count += 1
            self._reset_beat_state()

    def _fire_resolve_event(self) -> None:
        """
        Notify listeners that the beat has resolved.
        """
        for listener in self.resolve_listeners:
            listener(self.beat_count, self.had_successful_click, self.had_wrong_click)

    def _reset_beat_state(self) -> None:
        """
        Reset state for the next beat.
        """
        self.had_successful_click = False
        self.had_wrong_click = False
        self.beat_resolved = False

    def evaluate_click(self) -> ClickResult:
        """
        Evaluate a click at the current time.

        :returns: The click timing result
        :rtype: ClickResult
        """
        # Only one click attempt per beat
        if self.had_successful_click or self.had_wrong_click:
            return ClickResult.BLOCKED

        center = self.get_beat_center_ms()
        window_start = center - self.early_window_ms
        window_end = center + self.late_window_ms

        # Before the timing window
        if self.elapsed_ms < window_start:
            self.had_wrong_click = True
            return ClickResult.EARLY

        # After the timing window
        if self.elapsed_ms > window_end:
            self.had_wrong_click = True
            return ClickResult.LATE

        # Within the timing window
        self.had_successful_click = True
        distance_from_center = abs(self.elapsed_ms - center)

        if distance_from_center <= self.perfect_window_ms:
            return ClickResult.PERFECT
        else:
            return ClickResult.GOOD

    def is_in_timing_window(self) -> bool:
        """
        Check if the current time is within the timing window.

        :returns: True if within the timing window
        :rtype: bool
        """
        center = self.get_beat_center_ms()
        window_start = center - self.early_window_ms
        window_end = center + self.late_window_ms
        return window_start <= self.elapsed_ms <= window_end

    def is_in_perfect_window(self) -> bool:
        """
        Check if the current time is within the perfect window.

        :returns: True if within the perfect window
        :rtype: bool
        """
        center = self.get_beat_center_ms()
        distance = abs(self.elapsed_ms - center)
        return distance <= self.perfect_window_ms
