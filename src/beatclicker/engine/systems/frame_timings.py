"""
Rolling record of how long recent frames took.

Chrono adds each finished frame to a FrameTimings. Anything that reports
performance reads the frame rate, average times, and worst times from it.

Classes:
    FramePhase: The phases of a frame that are timed separately
    FrameTimings: Rolling record of recent frames
"""

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto


class FramePhase(Enum):
    """
    A phase of the main loop that is timed separately.

    PRESENT is the part of rendering that shows the finished frame in the
    window. It is not included in RENDER. How long it takes depends on the
    operating system, and may include waiting for the display.
    """

    EVENTS = auto()
    FIXED_UPDATE = auto()
    UPDATE = auto()
    RENDER = auto()
    PRESENT = auto()


@dataclass(frozen=True)
class _FrameRecord:
    """
    The timing of one frame.

    :ivar duration: Seconds from the start of this frame to the start of the next
    :vartype duration: float
    :ivar phase_times: Seconds spent working in each phase that ran
    :vartype phase_times: dict[FramePhase, float]
    """

    duration: float
    phase_times: dict[FramePhase, float]

    def get_work_time(self, phases: tuple[FramePhase, ...]) -> float:
        """
        Get the total time spent in the given phases.

        :param phases: The phases to total
        :type phases: tuple[FramePhase, ...]
        :returns: Time in seconds. Phases that did not run count as zero.
        :rtype: float
        """
        return sum(self.phase_times.get(phase, 0.0) for phase in phases)


class FrameTimings:
    """
    Rolling record of recent frames.

    Keeps enough frames to cover a window of time and drops older ones. A
    frame's duration includes time spent waiting for the frame rate limit; its
    phase times include only work.

    Functions that take phases combine them within each frame. With no phases
    given, they cover the frame's whole work time.

    Instance Variables
    ==================

    :ivar window: Seconds of recent frames to keep
    :vartype window: float
    :ivar _frames: Recorded frames, oldest first
    :vartype _frames: deque[_FrameRecord]
    :ivar _total_duration: Combined duration of the recorded frames, in seconds
    :vartype _total_duration: float
    """

    def __init__(self, window: float = 1.0) -> None:
        """
        Initialize an empty record.

        :param window: Seconds of recent frames to keep. Defaults to 1.
        :type window: float
        :raises ValueError: If window is not positive
        """
        if window <= 0.0:
            raise ValueError(f"window must be positive, got {window}")
        self.window: float = window
        self._frames: deque[_FrameRecord] = deque()
        self._total_duration: float = 0.0

    @property
    def frame_count(self) -> int:
        """
        Get the number of frames currently recorded.

        :returns: The number of frames
        :rtype: int
        """
        return len(self._frames)

    @property
    def fps(self) -> float:
        """
        Get the average frame rate.

        :returns: Frames per second, or 0 if nothing is recorded
        :rtype: float
        """
        if self._total_duration <= 0.0:
            return 0.0
        return len(self._frames) / self._total_duration

    def add_frame(self, duration: float, phase_times: dict[FramePhase, float]) -> None:
        """
        Record a finished frame, dropping frames older than the window.

        :param duration: Seconds from the start of the frame to the start of the next
        :type duration: float
        :param phase_times: Seconds spent working in each phase that ran
        :type phase_times: dict[FramePhase, float]
        """
        self._frames.append(_FrameRecord(duration, dict(phase_times)))
        self._total_duration += duration

        # Drop the oldest frame only while the rest still cover the window. The
        # newest frame always stays, even if it is longer than the window.
        while (len(self._frames) > 1
               and self._total_duration - self._frames[0].duration >= self.window):
            self._total_duration -= self._frames.popleft().duration

    def get_average_time(self, *phases: FramePhase) -> float:
        """
        Get the average time per frame spent in the given phases.

        :param phases: The phases to combine. Defaults to all of them.
        :type phases: FramePhase
        :returns: Time in seconds, or 0 if nothing is recorded
        :rtype: float
        """
        if not self._frames:
            return 0.0
        return sum(self._get_work_times(phases)) / len(self._frames)

    def get_worst_time(self, *phases: FramePhase) -> float:
        """
        Get the longest time any one frame spent in the given phases.

        :param phases: The phases to combine. Defaults to all of them.
        :type phases: FramePhase
        :returns: Time in seconds, or 0 if nothing is recorded
        :rtype: float
        """
        return max(self._get_work_times(phases), default=0.0)

    def get_percentile_time(self, percentile: float, *phases: FramePhase) -> float:
        """
        Get the time that a percentage of frames did not exceed.

        Shows how slow the slower frames are without depending on a single one,
        as get_worst_time() does.

        :param percentile: The percentage of frames, from 0 to 100
        :type percentile: float
        :param phases: The phases to combine. Defaults to all of them.
        :type phases: FramePhase
        :returns: Time in seconds, or 0 if nothing is recorded
        :rtype: float
        :raises ValueError: If percentile is not from 0 to 100
        """
        if not 0.0 <= percentile <= 100.0:
            raise ValueError(f"percentile must be from 0 to 100, got {percentile}")
        times = sorted(self._get_work_times(phases))
        if not times:
            return 0.0
        return times[max(0, math.ceil(len(times) * percentile / 100.0) - 1)]

    def _get_work_times(self, phases: tuple[FramePhase, ...]) -> list[float]:
        """
        Get each recorded frame's time in the given phases.

        :param phases: The phases to combine, or an empty tuple for all of them
        :type phases: tuple[FramePhase, ...]
        :returns: Times in seconds, oldest frame first
        :rtype: list[float]
        """
        included = phases if phases else tuple(FramePhase)
        return [frame.get_work_time(included) for frame in self._frames]
