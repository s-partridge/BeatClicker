"""
Beat tracking and timing evaluation for BeatClicker.

This module provides the central timing authority that manages tempo,
tracks beat progress, and evaluates click timing.

Classes:
- ClickResult: Enum representing click timing evaluation results
- BeatTracker: Central timing authority
"""

from enum import Enum, auto
from typing import Callable, List


class ClickResult(Enum):
    """
    Result of evaluating a click against the current beat timing.

    :cvar PERFECT: Click within ±50ms of beat center
    :cvar GOOD: Click within ±100ms of beat center (but outside ±50ms)
    :cvar EARLY: Click before the timing window opened
    :cvar LATE: Click after the timing window closed
    :cvar BLOCKED: Click rejected because an early click already occurred this beat
    """

    PERFECT = auto()
    GOOD = auto()
    EARLY = auto()
    LATE = auto()
    BLOCKED = auto()


# Default timing window sizes (milliseconds from beat center)
PERFECT_WINDOW_MS = 50
GOOD_WINDOW_MS = 100


class BeatTracker:
    """
    Central timing authority managing tempo and beat evaluation.

    Tracks elapsed time within the current beat, determines when beats
    complete, and evaluates click timing against the timing window.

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
    :ivar clicked_this_beat: Whether a click has been registered this beat
    :vartype clicked_this_beat: bool
    :ivar blocked_this_beat: Whether further clicks are blocked this beat
    :vartype blocked_this_beat: bool
    :ivar beat_listeners: Callbacks invoked when a beat completes
    :vartype beat_listeners: List[Callable[[int], None]]
    """

    def __init__(self, bpm: float = 120.0,
                 perfect_window_ms: int = PERFECT_WINDOW_MS,
                 good_window_ms: int = GOOD_WINDOW_MS,
                 offset_ms: float = 0.0) -> None:
        """
        Initialize the beat tracker.

        :param bpm: Beats per minute. Defaults to 120.
        :type bpm: float
        :param perfect_window_ms: Perfect timing window in ms. Defaults to 50.
        :type perfect_window_ms: int
        :param good_window_ms: Good timing window in ms. Defaults to 100.
        :type good_window_ms: int
        :param offset_ms: Calibration offset in ms. Positive values shift the
            timing window later (use if clicks register early). Defaults to 0.
        :type offset_ms: float
        """
        self.bpm = bpm
        self.beat_duration_ms = 60000.0 / bpm
        self.elapsed_ms = 0.0
        self.offset_ms = offset_ms
        self.beat_count = 0
        self.clicked_this_beat = False
        self.blocked_this_beat = False
        self.perfect_window_ms = perfect_window_ms
        self.good_window_ms = good_window_ms
        self.beat_listeners: List[Callable[[int], None]] = []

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

        Positive offset shifts the timing window later in the beat,
        compensating for clicks that register early. Negative offset
        shifts the window earlier.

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

    def register_beat_listener(self, callback: Callable[[int], None]) -> None:
        """
        Register a callback to be invoked when a beat completes.

        :param callback: Function receiving the beat count
        :type callback: Callable[[int], None]
        """
        self.beat_listeners.append(callback)

    def update(self, dt_ms: int) -> None:
        """
        Advance time and check for beat completion.

        :param dt_ms: Elapsed time in milliseconds since last update
        :type dt_ms: int
        """
        self.elapsed_ms += dt_ms

        # Check if beat completed
        while self.elapsed_ms >= self.beat_duration_ms:
            self.elapsed_ms -= self.beat_duration_ms
            self.beat_count += 1
            self.clicked_this_beat = False
            self.blocked_this_beat = False

            # Notify listeners
            for listener in self.beat_listeners:
                listener(self.beat_count)

    def evaluate_click(self) -> ClickResult:
        """
        Evaluate a click at the current time.

        Determine how close the click is to the beat center (adjusted by
        calibration offset) and return the appropriate result. Early clicks
        block further clicks for the remainder of the beat.

        :returns: The click timing result
        :rtype: ClickResult
        """
        # Check if clicks are blocked this beat
        if self.blocked_this_beat:
            return ClickResult.BLOCKED

        # Calculate adjusted beat center (offset shifts the target)
        beat_center_ms = (self.beat_duration_ms / 2.0) + self.offset_ms
        distance_from_center = abs(self.elapsed_ms - beat_center_ms)

        # Determine timing window boundaries
        window_start = beat_center_ms - self.good_window_ms
        window_end = beat_center_ms + self.good_window_ms

        # Check if before the timing window
        if self.elapsed_ms < window_start:
            self.blocked_this_beat = True
            self.clicked_this_beat = True
            return ClickResult.EARLY

        # Check if after the timing window
        if self.elapsed_ms > window_end:
            return ClickResult.LATE

        # Within the timing window - register the click
        self.clicked_this_beat = True

        # Determine precision
        if distance_from_center <= self.perfect_window_ms:
            return ClickResult.PERFECT
        else:
            return ClickResult.GOOD

    def is_in_timing_window(self) -> bool:
        """
        Check if the current time is within the timing window.

        :returns: True if within the good timing window
        :rtype: bool
        """
        beat_center_ms = (self.beat_duration_ms / 2.0) + self.offset_ms
        distance_from_center = abs(self.elapsed_ms - beat_center_ms)
        return distance_from_center <= self.good_window_ms
