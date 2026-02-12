"""
Pattern management for musical variation in BeatClicker.

This module provides pattern-based composition, allowing instruments
to play varied notes based on beat position within measures. Drums
follow rhythmic patterns while melodic instruments play harmonically
correct chord tones.

Classes:
- PatternMode: Enum of melodic pattern selection modes
- ChordType: Enum of chord qualities
- Chord: Defines chord tones for a scale degree
- DrumHit: A single drum note with velocity
- MelodicNote: A single melodic note with velocity
- BeatNotes: Complete note data for a single beat
- DrumPattern: Maps beat positions to drum hits
- MelodicPattern: Maps beat positions to scale degrees
- PatternManager: Orchestrates pattern selection and note generation
"""

import random
from enum import Enum, auto
from typing import Dict, List, NamedTuple, Optional, Set

from beatclicker.core.audio_manager import (
    GM_DRUM_BASS, GM_DRUM_SNARE, GM_DRUM_CLOSED_HIHAT, InstrumentVoice
)
from beatclicker.core.instrument_manager import InstrumentType
from beatclicker.core.measure_tracker import MeasureTracker, TimeSignature, TIME_4_4
from beatclicker.core.music_theory import Scale, ScaleType


class PatternMode(Enum):
    """
    Mode for selecting melodic notes.

    :cvar RANDOM: Select a random note from the scale each beat
    :cvar SEQUENTIAL: Step through scale degrees sequentially
    :cvar MEASURE: Use a pre-defined pattern per measure
    """

    RANDOM = auto()
    SEQUENTIAL = auto()
    MEASURE = auto()


class ChordType(Enum):
    """
    Quality of a chord (triad type).

    :cvar MAJOR: Major triad (root, major 3rd, perfect 5th)
    :cvar MINOR: Minor triad (root, minor 3rd, perfect 5th)
    :cvar DIMINISHED: Diminished triad (root, minor 3rd, diminished 5th)
    """

    MAJOR = auto()
    MINOR = auto()
    DIMINISHED = auto()


class Chord(NamedTuple):
    """
    A chord definition with intervals from root.

    Intervals are in scale degrees, not semitones. The third and fifth
    are relative to the chord root (the scale degree this chord is built on).

    :ivar chord_type: The quality of the chord
    :vartype chord_type: ChordType
    :ivar third_offset: Interval to the third (2 for major scale)
    :vartype third_offset: int
    :ivar fifth_offset: Interval to the fifth (4 for major scale)
    :vartype fifth_offset: int
    """

    chord_type: ChordType
    third_offset: int
    fifth_offset: int


# Chord built on each scale degree in major scale (using scale degree offsets)
# Example: I chord (degree 1) has third at degree 3, fifth at degree 5
# ii chord (degree 2) has third at degree 4, fifth at degree 6
SCALE_CHORDS: Dict[int, Chord] = {
    1: Chord(ChordType.MAJOR, 2, 4),      # I: 1-3-5
    2: Chord(ChordType.MINOR, 2, 4),      # ii: 2-4-6
    3: Chord(ChordType.MINOR, 2, 4),      # iii: 3-5-7
    4: Chord(ChordType.MAJOR, 2, 4),      # IV: 4-6-8(1)
    5: Chord(ChordType.MAJOR, 2, 4),      # V: 5-7-9(2)
    6: Chord(ChordType.MINOR, 2, 4),      # vi: 6-8(1)-10(3)
    7: Chord(ChordType.DIMINISHED, 2, 4), # vii°: 7-9(2)-11(4)
}


class DrumHit(NamedTuple):
    """
    A single drum hit.

    :ivar note: MIDI note number for the drum sound
    :vartype note: int
    :ivar velocity: Hit velocity (0-127)
    :vartype velocity: int
    """

    note: int
    velocity: int


class MelodicNote(NamedTuple):
    """
    A single melodic note.

    :ivar note: MIDI note number
    :vartype note: int
    :ivar velocity: Note velocity (0-127)
    :vartype velocity: int
    """

    note: int
    velocity: int


class BeatNotes(NamedTuple):
    """
    Complete note output for a single beat.

    :ivar drum_hits: List of drum hits to play
    :vartype drum_hits: List[DrumHit]
    :ivar melodic_notes: List of melodic notes to play
    :vartype melodic_notes: List[MelodicNote]
    """

    drum_hits: List[DrumHit]
    melodic_notes: List[MelodicNote]


class DrumPattern:
    """
    Maps beat positions to drum hits.

    Defines which drums play on which beats within a measure.

    :ivar pattern: Dict mapping beat position (1-indexed) to list of drum hits
    :vartype pattern: Dict[int, List[DrumHit]]
    """

    def __init__(self, pattern: Dict[int, List[DrumHit]]) -> None:
        """
        Initialize a drum pattern.

        :param pattern: Dict mapping beat position to drum hits
        :type pattern: Dict[int, List[DrumHit]]
        """
        self.pattern = pattern

    def get_hits(self, beat_in_measure: int) -> List[DrumHit]:
        """
        Return drum hits for a beat position.

        :param beat_in_measure: Beat position (1-indexed)
        :type beat_in_measure: int
        :returns: List of drum hits, or empty list if none
        :rtype: List[DrumHit]
        """
        return self.pattern.get(beat_in_measure, [])


class MelodicPattern:
    """
    Maps beat positions to scale degrees.

    Defines which scale degree to play on each beat within a measure.

    :ivar pattern: Dict mapping beat position (1-indexed) to scale degree
    :vartype pattern: Dict[int, int]
    """

    def __init__(self, pattern: Dict[int, int]) -> None:
        """
        Initialize a melodic pattern.

        :param pattern: Dict mapping beat position to scale degree (1-indexed)
        :type pattern: Dict[int, int]
        """
        self.pattern = pattern

    def get_degree(self, beat_in_measure: int) -> Optional[int]:
        """
        Return the scale degree for a beat position.

        :param beat_in_measure: Beat position (1-indexed)
        :type beat_in_measure: int
        :returns: Scale degree (1-indexed), or None if no note
        :rtype: Optional[int]
        """
        return self.pattern.get(beat_in_measure)


# Pre-defined drum patterns
DRUM_PATTERN_BASIC_ROCK = DrumPattern({
    1: [DrumHit(GM_DRUM_BASS, 100)],
    2: [DrumHit(GM_DRUM_SNARE, 100), DrumHit(GM_DRUM_CLOSED_HIHAT, 70)],
    3: [DrumHit(GM_DRUM_BASS, 100)],
    4: [DrumHit(GM_DRUM_SNARE, 100), DrumHit(GM_DRUM_CLOSED_HIHAT, 70)],
})

DRUM_PATTERN_KICK_ONLY = DrumPattern({
    1: [DrumHit(GM_DRUM_BASS, 100)],
    2: [DrumHit(GM_DRUM_BASS, 80)],
    3: [DrumHit(GM_DRUM_BASS, 100)],
    4: [DrumHit(GM_DRUM_BASS, 80)],
})

# Pre-defined melodic patterns (scale degrees)
MELODIC_PATTERN_ARPEGGIO_UP = MelodicPattern({
    1: 1,  # Root
    2: 3,  # Third
    3: 5,  # Fifth
    4: 8,  # Octave (degree 8 = root + 1 octave)
})

MELODIC_PATTERN_ARPEGGIO_DOWN = MelodicPattern({
    1: 8,  # Octave
    2: 5,  # Fifth
    3: 3,  # Third
    4: 1,  # Root
})

MELODIC_PATTERN_ROOT_FIFTH = MelodicPattern({
    1: 1,  # Root
    2: 5,  # Fifth
    3: 1,  # Root
    4: 5,  # Fifth
})

# Default velocity for generated notes
DEFAULT_VELOCITY = 100


class PatternManager:
    """
    Orchestrate pattern selection and note generation for all instruments.

    Manages the scale, measure tracking, and pattern modes to produce
    harmonically correct notes for each beat. The lead instrument plays
    melody notes while harmony instruments play chord tones.

    :ivar scale: The musical scale for note generation
    :vartype scale: Scale
    :ivar measure_tracker: Tracks beat position within measures
    :vartype measure_tracker: MeasureTracker
    :ivar drum_pattern: The current drum pattern
    :vartype drum_pattern: DrumPattern
    :ivar melodic_pattern: The current melodic pattern (for MEASURE mode)
    :vartype melodic_pattern: MelodicPattern
    :ivar melodic_mode: Mode for selecting melodic notes
    :vartype melodic_mode: PatternMode
    :ivar melodic_range_low: Lowest MIDI note for melodic instruments
    :vartype melodic_range_low: int
    :ivar melodic_range_high: Highest MIDI note for melodic instruments
    :vartype melodic_range_high: int
    :ivar lead_instrument: Which instrument plays melody (others harmonize)
    :vartype lead_instrument: InstrumentType
    :ivar sequential_index: Current position in sequential mode
    :vartype sequential_index: int
    """

    def __init__(
        self,
        scale: Optional[Scale] = None,
        time_signature: TimeSignature = TIME_4_4,
        drum_pattern: Optional[DrumPattern] = None,
        melodic_pattern: Optional[MelodicPattern] = None,
        melodic_mode: PatternMode = PatternMode.RANDOM,
        melodic_range: tuple = (60, 72),
        lead_instrument: InstrumentType = InstrumentType.TRUMPET
    ) -> None:
        """
        Initialize the pattern manager.

        :param scale: Musical scale for note generation. Defaults to C Major.
        :type scale: Optional[Scale]
        :param time_signature: Time signature. Defaults to 4/4.
        :type time_signature: TimeSignature
        :param drum_pattern: Drum pattern. Defaults to BASIC_ROCK.
        :type drum_pattern: Optional[DrumPattern]
        :param melodic_pattern: Melodic pattern for MEASURE mode.
        :type melodic_pattern: Optional[MelodicPattern]
        :param melodic_mode: How melodic notes are selected. Defaults to RANDOM.
        :type melodic_mode: PatternMode
        :param melodic_range: (low, high) MIDI range for melody. Defaults to (60, 72).
        :type melodic_range: tuple
        :param lead_instrument: Lead instrument type. Defaults to TRUMPET.
        :type lead_instrument: InstrumentType
        """
        self.scale = scale if scale else Scale(root=60, scale_type=ScaleType.MAJOR)
        self.measure_tracker = MeasureTracker(time_signature)
        self.drum_pattern = drum_pattern if drum_pattern else DRUM_PATTERN_BASIC_ROCK
        self.melodic_pattern = melodic_pattern if melodic_pattern else MELODIC_PATTERN_ARPEGGIO_UP
        self.melodic_mode = melodic_mode
        self.melodic_range_low = melodic_range[0]
        self.melodic_range_high = melodic_range[1]
        self.lead_instrument = lead_instrument
        self.sequential_index = 0

        # Cache scale notes in range for random selection
        self._scale_notes_cache: Optional[List[int]] = None

    def _get_scale_notes_in_range(self) -> List[int]:
        """
        Return cached scale notes within the melodic range.

        :returns: List of MIDI notes in the scale within range
        :rtype: List[int]
        """
        if self._scale_notes_cache is None:
            self._scale_notes_cache = self.scale.get_notes_in_range(
                self.melodic_range_low, self.melodic_range_high
            )
        return self._scale_notes_cache

    def _get_melody_degree(self, beat_id: int) -> int:
        """
        Determine the scale degree for the melody on this beat.

        :param beat_id: The beat ID
        :type beat_id: int
        :returns: Scale degree (1-indexed)
        :rtype: int
        """
        if self.melodic_mode == PatternMode.RANDOM:
            # Random degree from 1 to scale length
            degree_count = self.scale.get_degree_count()
            return random.randint(1, degree_count)

        elif self.melodic_mode == PatternMode.SEQUENTIAL:
            # Step through degrees sequentially
            degree_count = self.scale.get_degree_count()
            degree = (self.sequential_index % degree_count) + 1
            self.sequential_index += 1
            return degree

        elif self.melodic_mode == PatternMode.MEASURE:
            # Use the melodic pattern
            beat_in_measure = self.measure_tracker.get_beat_in_measure(beat_id)
            degree = self.melodic_pattern.get_degree(beat_in_measure)
            return degree if degree else 1

        return 1

    def _get_melody_note(self, beat_id: int) -> int:
        """
        Return the melody note for this beat.

        :param beat_id: The beat ID
        :type beat_id: int
        :returns: MIDI note number
        :rtype: int
        """
        degree = self._get_melody_degree(beat_id)
        return self.scale.get_degree(degree)

    def _get_harmony_note(self, melody_degree: int, harmony_index: int) -> int:
        """
        Return a harmony note based on the melody degree.

        Harmony instruments play chord tones (3rd or 5th of the chord
        built on the current melody note's scale degree).

        :param melody_degree: The scale degree of the melody
        :type melody_degree: int
        :param harmony_index: Which harmony voice (0 = 3rd, 1 = 5th)
        :type harmony_index: int
        :returns: MIDI note number
        :rtype: int
        """
        # Normalize degree to 1-7 for chord lookup
        normalized_degree = ((melody_degree - 1) % 7) + 1
        chord = SCALE_CHORDS.get(normalized_degree, SCALE_CHORDS[1])

        if harmony_index == 0:
            # Play the third
            harmony_degree = melody_degree + chord.third_offset
        else:
            # Play the fifth
            harmony_degree = melody_degree + chord.fifth_offset

        return self.scale.get_degree(harmony_degree)

    def get_notes_for_beat(
        self,
        beat_id: int,
        owned_instruments: Set[InstrumentType]
    ) -> BeatNotes:
        """
        Generate all notes to play for a given beat.

        Returns drum hits based on the drum pattern and melodic notes
        based on owned instruments and current pattern mode.

        :param beat_id: The beat ID (0-indexed sequential)
        :type beat_id: int
        :param owned_instruments: Set of owned instrument types
        :type owned_instruments: Set[InstrumentType]
        :returns: Complete note data for the beat
        :rtype: BeatNotes
        """
        drum_hits: List[DrumHit] = []
        melodic_notes: List[MelodicNote] = []

        beat_in_measure = self.measure_tracker.get_beat_in_measure(beat_id)

        # Drums
        if InstrumentType.DRUM in owned_instruments:
            drum_hits = self.drum_pattern.get_hits(beat_in_measure)

        # Melodic instruments
        melodic_instruments = owned_instruments - {InstrumentType.DRUM}
        if not melodic_instruments:
            return BeatNotes(drum_hits, melodic_notes)

        # Get the melody degree first
        melody_degree = self._get_melody_degree(beat_id)
        melody_note = self.scale.get_degree(melody_degree)

        # Track harmony assignment
        harmony_index = 0

        # Sort instruments for consistent ordering
        sorted_instruments = sorted(melodic_instruments, key=lambda x: x.value)

        for instrument in sorted_instruments:
            if instrument == self.lead_instrument:
                # Lead plays the melody
                melodic_notes.append(MelodicNote(melody_note, DEFAULT_VELOCITY))
            else:
                # Harmony instruments play chord tones
                harmony_note = self._get_harmony_note(melody_degree, harmony_index)
                melodic_notes.append(MelodicNote(harmony_note, DEFAULT_VELOCITY - 10))
                harmony_index = (harmony_index + 1) % 2  # Alternate 3rd/5th

        return BeatNotes(drum_hits, melodic_notes)

    def set_scale(self, scale: Scale) -> None:
        """
        Set a new scale and clear the cached notes.

        :param scale: The new scale
        :type scale: Scale
        """
        self.scale = scale
        self._scale_notes_cache = None

    def set_melodic_range(self, low: int, high: int) -> None:
        """
        Set the melodic range and clear the cached notes.

        :param low: Lowest MIDI note
        :type low: int
        :param high: Highest MIDI note
        :type high: int
        """
        self.melodic_range_low = low
        self.melodic_range_high = high
        self._scale_notes_cache = None

    def set_drum_pattern(self, pattern: DrumPattern) -> None:
        """
        Set the drum pattern.

        :param pattern: The new drum pattern
        :type pattern: DrumPattern
        """
        self.drum_pattern = pattern

    def set_melodic_pattern(self, pattern: MelodicPattern) -> None:
        """
        Set the melodic pattern (used in MEASURE mode).

        :param pattern: The new melodic pattern
        :type pattern: MelodicPattern
        """
        self.melodic_pattern = pattern

    def set_melodic_mode(self, mode: PatternMode) -> None:
        """
        Set the melodic note selection mode.

        :param mode: The new mode
        :type mode: PatternMode
        """
        self.melodic_mode = mode
        if mode == PatternMode.SEQUENTIAL:
            self.sequential_index = 0

    def set_lead_instrument(self, instrument: InstrumentType) -> None:
        """
        Set which instrument plays the melody.

        :param instrument: The lead instrument type
        :type instrument: InstrumentType
        """
        self.lead_instrument = instrument
