"""
Backward compatibility re-export for AudioManager.

The AudioManager class has been moved to engine/systems/audio_system.py
and renamed to AudioSystem. The interface has changed:

- initialize() no longer takes a catalog parameter
- Use register_instrument() to add instruments after initialize()
- play_instrument() now requires duration_ms as second parameter

.. deprecated::
    Import from beatclicker.engine.systems.audio_system instead.
"""

from beatclicker.engine.systems.audio_system import (
    AudioSystem as AudioManager,
    ActiveNote,
    GM_ACOUSTIC_GRAND_PIANO,
    GM_VIOLIN,
    GM_TRUMPET,
    GM_ACOUSTIC_BASS,
    GM_DRUM_BASS,
    GM_DRUM_SNARE,
    GM_DRUM_CLOSED_HIHAT,
    GM_DRUM_OPEN_HIHAT,
    GM_DRUM_CRASH,
    GM_DRUM_RIDE,
    BANK_MELODIC,
    BANK_PERCUSSION,
    DEFAULT_VELOCITY,
    FLUIDSYNTH_AVAILABLE,
    FLUIDSYNTH_ERROR,
)

__all__ = [
    "AudioManager",
    "ActiveNote",
    "GM_ACOUSTIC_GRAND_PIANO",
    "GM_VIOLIN",
    "GM_TRUMPET",
    "GM_ACOUSTIC_BASS",
    "GM_DRUM_BASS",
    "GM_DRUM_SNARE",
    "GM_DRUM_CLOSED_HIHAT",
    "GM_DRUM_OPEN_HIHAT",
    "GM_DRUM_CRASH",
    "GM_DRUM_RIDE",
    "BANK_MELODIC",
    "BANK_PERCUSSION",
    "DEFAULT_VELOCITY",
    "FLUIDSYNTH_AVAILABLE",
    "FLUIDSYNTH_ERROR",
]
