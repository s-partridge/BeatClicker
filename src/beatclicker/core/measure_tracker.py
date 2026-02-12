"""
Measure and beat position tracking for BeatClicker.

This module tracks the position of beats within musical measures,
enabling pattern-based composition where different beats in a measure
can have different musical characteristics.

Classes:
- TimeSignature: Named tuple representing a time signature
- MeasureTracker: Tracks beat position within measures
"""

from typing import NamedTuple


class TimeSignature(NamedTuple):
    """
    A musical time signature.

    :ivar beats_per_measure: Number of beats in one measure
    :vartype beats_per_measure: int
    :ivar beat_value: Note value that receives one beat (4 = quarter note)
    :vartype beat_value: int
    """

    beats_per_measure: int
    beat_value: int


# Common time signatures
TIME_4_4 = TimeSignature(beats_per_measure=4, beat_value=4)
TIME_3_4 = TimeSignature(beats_per_measure=3, beat_value=4)


class MeasureTracker:
    """
    Track beat position within musical measures.

    Converts beat IDs (sequential integers starting at 0) into
    measure-relative positions, enabling musical patterns that
    vary by beat position.

    :ivar time_signature: The time signature being tracked
    :vartype time_signature: TimeSignature
    """

    def __init__(self, time_signature: TimeSignature = TIME_4_4) -> None:
        """
        Initialize the measure tracker.

        :param time_signature: The time signature to use. Defaults to 4/4.
        :type time_signature: TimeSignature
        """
        self.time_signature = time_signature

    def get_beat_in_measure(self, beat_id: int) -> int:
        """
        Return the 1-indexed beat position within a measure.

        For 4/4 time, returns 1, 2, 3, or 4.

        :param beat_id: The beat ID (0-indexed sequential counter)
        :type beat_id: int
        :returns: Beat position within measure (1-indexed)
        :rtype: int
        """
        return (beat_id % self.time_signature.beats_per_measure) + 1

    def get_measure_number(self, beat_id: int) -> int:
        """
        Return the 1-indexed measure number for a beat.

        :param beat_id: The beat ID (0-indexed sequential counter)
        :type beat_id: int
        :returns: Measure number (1-indexed)
        :rtype: int
        """
        return (beat_id // self.time_signature.beats_per_measure) + 1

    def is_downbeat(self, beat_id: int) -> bool:
        """
        Check if this beat is the first beat of a measure (the downbeat).

        :param beat_id: The beat ID (0-indexed sequential counter)
        :type beat_id: int
        :returns: True if this is beat 1 of the measure
        :rtype: bool
        """
        return self.get_beat_in_measure(beat_id) == 1

    def is_strong_beat(self, beat_id: int) -> bool:
        """
        Check if this beat is a strong beat in the measure.

        In 4/4 time, beats 1 and 3 are strong.
        In 3/4 time, only beat 1 is strong.

        :param beat_id: The beat ID (0-indexed sequential counter)
        :type beat_id: int
        :returns: True if this is a strong beat
        :rtype: bool
        """
        beat_pos = self.get_beat_in_measure(beat_id)

        if self.time_signature.beats_per_measure == 4:
            return beat_pos in (1, 3)
        elif self.time_signature.beats_per_measure == 3:
            return beat_pos == 1
        else:
            # Default: only downbeat is strong
            return beat_pos == 1
