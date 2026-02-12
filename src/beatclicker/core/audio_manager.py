"""
Audio synthesis management for BeatClicker.

This module provides real-time audio synthesis using FluidSynth and
soundfonts. It maps game instruments to General MIDI program numbers
and provides functions for triggering notes with control over pitch,
velocity, and duration.

The AudioManager is designed to integrate with the game's beat system,
allowing instruments to play harmonically on beat events.

Classes:
- AudioConfig: Configuration for a single instrument's audio mapping
- AudioManager: FluidSynth wrapper for real-time synthesis
"""

import contextlib
import os
import sys
from enum import Enum, auto
from pathlib import Path
from typing import Dict, Generator, List, NamedTuple, Optional

# FluidSynth import with error handling for missing library
FLUIDSYNTH_ERROR: Optional[str] = None
try:
    import fluidsynth
    FLUIDSYNTH_AVAILABLE = True
except OSError as e:
    FLUIDSYNTH_AVAILABLE = False
    FLUIDSYNTH_ERROR = str(e)
    fluidsynth = None  # type: ignore


@contextlib.contextmanager
def _suppress_stderr() -> Generator[None, None, None]:
    """
    Temporarily suppress stderr output.

    Used to silence FluidSynth's internal warnings about unavailable
    drivers and devices that don't affect functionality.
    """
    # Flush any pending output
    sys.stderr.flush()

    # Save the original stderr file descriptor
    original_stderr_fd = sys.stderr.fileno()
    saved_stderr_fd = os.dup(original_stderr_fd)

    try:
        # Redirect stderr to devnull
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, original_stderr_fd)
        os.close(devnull)
        yield
    finally:
        # Restore stderr
        os.dup2(saved_stderr_fd, original_stderr_fd)
        os.close(saved_stderr_fd)


# General MIDI program numbers for standard instruments
GM_ACOUSTIC_GRAND_PIANO = 0
GM_VIOLIN = 40
GM_TRUMPET = 56
GM_ACOUSTIC_BASS = 32

# General MIDI drum note numbers (channel 9)
GM_DRUM_BASS = 36
GM_DRUM_SNARE = 38
GM_DRUM_CLOSED_HIHAT = 42
GM_DRUM_OPEN_HIHAT = 46
GM_DRUM_CRASH = 49
GM_DRUM_RIDE = 51

# Bank numbers
BANK_MELODIC = 0
BANK_PERCUSSION = 128

# Default velocity (0-127)
DEFAULT_VELOCITY = 100


class AudioConfig(NamedTuple):
    """
    Configuration for mapping a game instrument to MIDI.

    :ivar channel: MIDI channel (0-15, channel 9 reserved for drums)
    :vartype channel: int
    :ivar bank: Soundfont bank number (0 for melodic, 128 for percussion)
    :vartype bank: int
    :ivar program: General MIDI program number (0-127)
    :vartype program: int
    :ivar default_note: Default MIDI note to play (60 = middle C)
    :vartype default_note: int
    :ivar is_percussion: Whether this instrument uses the drum channel
    :vartype is_percussion: bool
    """

    channel: int
    bank: int
    program: int
    default_note: int
    is_percussion: bool = False


class InstrumentVoice(Enum):
    """
    Enumeration of audio voices available in the game.

    Each voice maps to a specific instrument sound from the soundfont.
    Multiple game instruments can share the same voice type.
    """

    DRUM_KIT = auto()
    TRUMPET = auto()
    VIOLIN = auto()


# Audio configuration for each voice type
VOICE_CONFIG: Dict[InstrumentVoice, AudioConfig] = {
    InstrumentVoice.DRUM_KIT: AudioConfig(
        channel=9,
        bank=BANK_PERCUSSION,
        program=0,
        default_note=GM_DRUM_BASS,
        is_percussion=True
    ),
    InstrumentVoice.TRUMPET: AudioConfig(
        channel=0,
        bank=BANK_MELODIC,
        program=GM_TRUMPET,
        default_note=60
    ),
    InstrumentVoice.VIOLIN: AudioConfig(
        channel=1,
        bank=BANK_MELODIC,
        program=GM_VIOLIN,
        default_note=60
    ),
}


class ActiveNote:
    """
    Track an active (currently playing) note.

    Used internally by AudioManager to manage note lifetimes and
    handle note-off events after duration expires.

    :ivar channel: MIDI channel the note is playing on
    :vartype channel: int
    :ivar note: MIDI note number
    :vartype note: int
    :ivar remaining_ms: Time remaining before note-off, or None if sustained
    :vartype remaining_ms: Optional[float]
    """

    def __init__(self, channel: int, note: int,
                 duration_ms: Optional[float] = None) -> None:
        """
        Initialize an active note.

        :param channel: MIDI channel
        :type channel: int
        :param note: MIDI note number
        :type note: int
        :param duration_ms: Duration in milliseconds, or None for sustained
        :type duration_ms: Optional[float]
        """
        self.channel = channel
        self.note = note
        self.remaining_ms = duration_ms

    def update(self, dt_ms: float) -> bool:
        """
        Update the note's remaining time.

        :param dt_ms: Elapsed time in milliseconds
        :type dt_ms: float
        :returns: True if the note has expired and should be stopped
        :rtype: bool
        """
        if self.remaining_ms is None:
            return False
        self.remaining_ms -= dt_ms
        return self.remaining_ms <= 0


class AudioManager:
    """
    Manage real-time audio synthesis using FluidSynth.

    Wraps the FluidSynth synthesizer to provide a simple interface for
    playing instrument sounds. Handles soundfont loading, channel
    configuration, and note lifetime management.

    :ivar synth: FluidSynth synthesizer object
    :vartype synth: Optional[fluidsynth.Synth]
    :ivar soundfont_id: ID of the loaded soundfont
    :vartype soundfont_id: Optional[int]
    :ivar active_notes: Currently playing notes
    :vartype active_notes: List[ActiveNote]
    :ivar initialized: Whether audio is ready for playback
    :vartype initialized: bool
    :ivar master_volume: Master volume level (0.0 to 1.0)
    :vartype master_volume: float
    """

    def __init__(self) -> None:
        """
        Initialize the audio manager in an uninitialized state.

        Call initialize() with a soundfont path to enable audio playback.
        """
        self.synth: Optional[fluidsynth.Synth] = None
        self.soundfont_id: Optional[int] = None
        self.active_notes: List[ActiveNote] = []
        self.initialized = False
        self.master_volume = 1.0

    @staticmethod
    def is_available() -> bool:
        """
        Check if FluidSynth library is available on this system.

        :returns: True if FluidSynth can be loaded
        :rtype: bool
        """
        return FLUIDSYNTH_AVAILABLE

    @staticmethod
    def get_availability_error() -> Optional[str]:
        """
        Return the error message if FluidSynth is not available.

        :returns: Error message, or None if available
        :rtype: Optional[str]
        """
        if FLUIDSYNTH_AVAILABLE:
            return None
        return FLUIDSYNTH_ERROR

    def initialize(self, soundfont_path: Path,
                   audio_driver: Optional[str] = None) -> bool:
        """
        Initialize the synthesizer and load a soundfont.

        :param soundfont_path: Path to the soundfont file (.sf2)
        :type soundfont_path: Path
        :param audio_driver: Audio driver to use (e.g., "dsound", "pulseaudio").
                             If None, FluidSynth selects automatically.
        :type audio_driver: Optional[str]
        :returns: True if initialization succeeded
        :rtype: bool
        """
        if self.initialized:
            self.shutdown()

        # Check if FluidSynth library is available
        if not FLUIDSYNTH_AVAILABLE:
            print("[AudioManager] ERROR: FluidSynth library not available.")
            print(f"[AudioManager] Details: {FLUIDSYNTH_ERROR}")
            print("[AudioManager] On Windows: Install FluidSynth and ensure "
                  "libfluidsynth.dll is in PATH.")
            print("[AudioManager] On Linux: Run 'sudo apt install fluidsynth'")
            return False

        # Verify soundfont file exists
        if not soundfont_path.exists():
            print(f"[AudioManager] ERROR: Soundfont file not found: "
                  f"{soundfont_path}")
            return False

        if not soundfont_path.is_file():
            print(f"[AudioManager] ERROR: Soundfont path is not a file: "
                  f"{soundfont_path}")
            return False

        # Create synthesizer and start audio driver
        # Suppress FluidSynth's warnings about unavailable drivers/devices
        with _suppress_stderr():
            try:
                self.synth = fluidsynth.Synth()
            except Exception as e:
                print(f"[AudioManager] ERROR: Failed to create FluidSynth "
                      f"synthesizer: {e}")
                return False

            try:
                if audio_driver:
                    self.synth.start(driver=audio_driver)
                else:
                    self.synth.start()
            except Exception as e:
                print(f"[AudioManager] ERROR: Failed to start audio driver: {e}")
                if audio_driver:
                    print(f"[AudioManager] Requested driver: {audio_driver}")
                print("[AudioManager] Available drivers depend on your system "
                      "configuration.")
                print("[AudioManager] On Windows, try: dsound, wasapi, or waveout")
                print("[AudioManager] On Linux, try: pulseaudio, alsa, or jack")
                self.shutdown()
                return False

            try:
                self.soundfont_id = self.synth.sfload(str(soundfont_path))
            except Exception as e:
                print(f"[AudioManager] ERROR: Exception loading soundfont: {e}")
                self.shutdown()
                return False

        if self.soundfont_id == -1:
            print(f"[AudioManager] ERROR: Failed to load soundfont: "
                  f"{soundfont_path}")
            print("[AudioManager] The file may be corrupted or in an "
                  "unsupported format.")
            self.shutdown()
            return False

        self._configure_channels()
        self.initialized = True
        print(f"[AudioManager] Initialized successfully with soundfont: "
              f"{soundfont_path.name}")
        return True

    def _configure_channels(self) -> None:
        """
        Configure MIDI channels with their assigned instruments.
        """
        if self.synth is None or self.soundfont_id is None:
            return

        for voice, config in VOICE_CONFIG.items():
            self.synth.program_select(
                config.channel,
                self.soundfont_id,
                config.bank,
                config.program
            )

    def shutdown(self) -> None:
        """
        Clean up audio resources.

        Stops all notes, deletes the synthesizer, and releases resources.
        Safe to call multiple times or when not initialized.
        """
        was_initialized = self.initialized

        if self.synth is not None:
            self.stop_all_notes()
            self.synth.delete()
            self.synth = None

        self.soundfont_id = None
        self.active_notes.clear()
        self.initialized = False

        if was_initialized:
            print("[AudioManager] Shut down.")

    def update(self, dt_ms: float) -> None:
        """
        Update active notes and handle expiration.

        Call this each frame to manage note lifetimes.

        :param dt_ms: Elapsed time in milliseconds
        :type dt_ms: float
        """
        if not self.initialized:
            return

        # Update notes and collect expired ones
        expired = []
        for note in self.active_notes:
            if note.update(dt_ms):
                expired.append(note)

        # Stop expired notes
        for note in expired:
            self._stop_note(note)
            self.active_notes.remove(note)

    def play_voice(self, voice: InstrumentVoice,
                   note: Optional[int] = None,
                   velocity: int = DEFAULT_VELOCITY,
                   duration_ms: Optional[float] = None) -> None:
        """
        Play a note using the specified voice.

        :param voice: The instrument voice to use
        :type voice: InstrumentVoice
        :param note: MIDI note number (0-127), or None for default
        :type note: Optional[int]
        :param velocity: Note velocity (0-127). Defaults to 100.
        :type velocity: int
        :param duration_ms: Note duration in milliseconds, or None for sustained
        :type duration_ms: Optional[float]
        """
        if not self.initialized or self.synth is None:
            return

        config = VOICE_CONFIG[voice]
        actual_note = note if note is not None else config.default_note

        # Apply master volume to velocity
        adjusted_velocity = int(velocity * self.master_volume)
        adjusted_velocity = max(0, min(127, adjusted_velocity))

        self.synth.noteon(config.channel, actual_note, adjusted_velocity)

        active = ActiveNote(config.channel, actual_note, duration_ms)
        self.active_notes.append(active)

    def play_drum(self, drum_note: int = GM_DRUM_BASS,
                  velocity: int = DEFAULT_VELOCITY,
                  duration_ms: float = 200.0) -> None:
        """
        Play a drum hit.

        Convenience function for percussion. Drums auto-stop after duration.

        :param drum_note: GM drum note number. Defaults to bass drum.
        :type drum_note: int
        :param velocity: Hit velocity (0-127). Defaults to 100.
        :type velocity: int
        :param duration_ms: Duration in milliseconds. Defaults to 200.
        :type duration_ms: float
        """
        self.play_voice(
            InstrumentVoice.DRUM_KIT,
            note=drum_note,
            velocity=velocity,
            duration_ms=duration_ms
        )

    def play_note(self, voice: InstrumentVoice, note: int,
                  velocity: int = DEFAULT_VELOCITY,
                  duration_ms: float = 500.0) -> None:
        """
        Play a melodic note with automatic release.

        Convenience function for melodic instruments with a default duration.

        :param voice: The instrument voice to use
        :type voice: InstrumentVoice
        :param note: MIDI note number (60 = middle C)
        :type note: int
        :param velocity: Note velocity (0-127). Defaults to 100.
        :type velocity: int
        :param duration_ms: Duration in milliseconds. Defaults to 500.
        :type duration_ms: float
        """
        self.play_voice(voice, note=note, velocity=velocity,
                        duration_ms=duration_ms)

    def stop_voice(self, voice: InstrumentVoice) -> None:
        """
        Stop all notes currently playing on a voice.

        :param voice: The voice to silence
        :type voice: InstrumentVoice
        """
        if not self.initialized:
            return

        config = VOICE_CONFIG[voice]
        notes_to_remove = [n for n in self.active_notes
                          if n.channel == config.channel]

        for note in notes_to_remove:
            self._stop_note(note)
            self.active_notes.remove(note)

    def stop_all_notes(self) -> None:
        """
        Stop all currently playing notes.
        """
        if not self.initialized or self.synth is None:
            return

        for note in self.active_notes:
            self._stop_note(note)
        self.active_notes.clear()

    def _stop_note(self, active_note: ActiveNote) -> None:
        """
        Send note-off for an active note.

        :param active_note: The note to stop
        :type active_note: ActiveNote
        """
        if self.synth is not None:
            self.synth.noteoff(active_note.channel, active_note.note)

    def set_master_volume(self, volume: float) -> None:
        """
        Set the master volume level.

        :param volume: Volume level from 0.0 (silent) to 1.0 (full)
        :type volume: float
        """
        self.master_volume = max(0.0, min(1.0, volume))

    def get_master_volume(self) -> float:
        """
        Return the current master volume level.

        :returns: Volume level from 0.0 to 1.0
        :rtype: float
        """
        return self.master_volume

    def is_initialized(self) -> bool:
        """
        Check whether audio is ready for playback.

        :returns: True if initialized and ready
        :rtype: bool
        """
        return self.initialized
