"""
Core game logic for BeatClicker.

This module contains the game logic layer, which is independent of PyGame
and can be unit tested without a display.

Classes:
- Beat: An individual beat object with position and state
- BeatState: Enum representing beat lifecycle states
- ClickResult: Enum representing the result of a click evaluation
- BeatTracker: Central timing authority managing beats and evaluation
- ChainTracker: Tracks consecutive successful clicks
- CurrencyManager: Manages note currency
- InstrumentType: Enum of available instrument types
- InstrumentManager: Tracks owned instruments and calculates idle income
- SaveManager: Handles saving and loading game state
- AudioManager: FluidSynth wrapper for real-time audio synthesis
- InstrumentVoice: Enum of available audio voices
- Scale: Musical scale with note generation and membership checking
- ScaleType: Enum of available musical scale types
- MeasureTracker: Tracks beat position within measures
- PhraseTracker: Tracks measure position within phrases
- TimeSignature: Named tuple representing a time signature
- PatternManager: Orchestrates pattern selection and note generation
- PatternMode: Enum of melodic pattern selection modes
- ChordProgression: Defines chord sequence across a phrase
- DrumPattern: Maps beat positions to drum hits
- MelodicPattern: Maps beat positions to scale degrees
- DrumHit: A single drum note with velocity
- MelodicNote: A single melodic note with velocity
- BeatNotes: Complete note data for a single beat
- Instrument: Complete instrument definition with economy and audio properties

Functions:
- load_catalog: Load instrument definitions from config
"""

from beatclicker.core.beat import Beat, BeatState
from beatclicker.core.beat_tracker import BeatTracker, ClickResult
from beatclicker.core.chain_tracker import ChainTracker
from beatclicker.core.currency_manager import CurrencyManager
from beatclicker.core.instrument_manager import InstrumentManager, InstrumentType
from beatclicker.core.save_manager import SaveManager
from beatclicker.core.audio_manager import AudioManager, InstrumentVoice
from beatclicker.core.music_theory import Scale, ScaleType
from beatclicker.core.measure_tracker import (
    MeasureTracker, PhraseTracker, TimeSignature, TIME_4_4, TIME_3_4
)
from beatclicker.core.pattern_manager import (
    PatternManager, PatternMode, ChordProgression,
    DrumPattern, MelodicPattern, DrumHit, MelodicNote, BeatNotes
)
from beatclicker.core.instrument import Instrument
from beatclicker.core.catalog import load_catalog

__all__ = [
    "AudioManager",
    "Beat",
    "BeatNotes",
    "BeatState",
    "BeatTracker",
    "ChordProgression",
    "ClickResult",
    "ChainTracker",
    "CurrencyManager",
    "DrumHit",
    "DrumPattern",
    "Instrument",
    "InstrumentManager",
    "InstrumentType",
    "InstrumentVoice",
    "load_catalog",
    "MeasureTracker",
    "MelodicNote",
    "MelodicPattern",
    "PatternManager",
    "PatternMode",
    "PhraseTracker",
    "SaveManager",
    "Scale",
    "ScaleType",
    "TIME_3_4",
    "TIME_4_4",
    "TimeSignature",
]
