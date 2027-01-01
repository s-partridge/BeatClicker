"""Tests for how AudioSystem reports that audio cannot start."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from beatclicker.engine.systems import audio_system
from beatclicker.engine.systems.audio_system import AudioError, AudioSystem
from beatclicker.engine.systems.midi_instrument import MidiInstrument


class FakeSynth:
    """Stands in for fluidsynth.Synth, so that tests need no audio device."""

    def __init__(self) -> None:
        self.audio_driver: object | None = None
        self.driver_starts: bool = True
        self.loaded_id: int = 1
        self.start_error: Exception | None = None
        self.load_error: Exception | None = None
        self.requested_driver: str | None = None
        self.deleted: bool = False

    def start(self, driver: str | None = None) -> None:
        self.requested_driver = driver
        if self.start_error is not None:
            raise self.start_error
        if self.driver_starts:
            self.audio_driver = object()

    def sfload(self, filename: str) -> int:
        if self.load_error is not None:
            raise self.load_error
        return self.loaded_id

    def delete(self) -> None:
        self.deleted = True


@pytest.fixture
def synth(monkeypatch: pytest.MonkeyPatch) -> FakeSynth:
    """The synthesizer that AudioSystem gets when it creates one."""
    synth = FakeSynth()
    monkeypatch.setattr(audio_system, "FLUIDSYNTH_AVAILABLE", True)
    monkeypatch.setattr(audio_system, "fluidsynth", SimpleNamespace(Synth=lambda: synth))
    return synth


@pytest.fixture
def soundfont(tmp_path: Path) -> Path:
    path = tmp_path / "test.sf2"
    path.write_bytes(b"")
    return path


def assert_not_initialized(system: AudioSystem) -> None:
    assert not system.is_initialized()
    assert system.synth is None
    assert system.soundfont_id is None


class TestStarting:
    def test_set_up_initializes(self, synth: FakeSynth, soundfont: Path) -> None:
        system = AudioSystem(soundfont, audio_driver="dsound")
        system.set_up()
        assert system.is_initialized()
        assert system.soundfont_id == synth.loaded_id
        assert synth.requested_driver == "dsound"

    def test_set_up_without_soundfont_does_nothing(self) -> None:
        system = AudioSystem()
        system.set_up()
        assert_not_initialized(system)


class TestFailures:
    def test_missing_library(self, soundfont: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(audio_system, "FLUIDSYNTH_AVAILABLE", False)
        monkeypatch.setattr(audio_system, "FLUIDSYNTH_ERROR", "library is missing")
        system = AudioSystem(soundfont)
        with pytest.raises(AudioError, match="library is missing"):
            system.set_up()
        assert_not_initialized(system)

    def test_missing_soundfont(self, synth: FakeSynth, tmp_path: Path) -> None:
        system = AudioSystem(tmp_path / "missing.sf2")
        with pytest.raises(AudioError, match="missing.sf2"):
            system.set_up()
        assert_not_initialized(system)

    def test_soundfont_is_folder(self, synth: FakeSynth, tmp_path: Path) -> None:
        system = AudioSystem(tmp_path)
        with pytest.raises(AudioError, match="not found"):
            system.set_up()
        assert_not_initialized(system)

    def test_driver_does_not_start(self, synth: FakeSynth, soundfont: Path) -> None:
        """pyfluidsynth reports this only by leaving audio_driver empty."""
        synth.driver_starts = False
        system = AudioSystem(soundfont)
        with pytest.raises(AudioError, match="audio device"):
            system.set_up()
        assert_not_initialized(system)
        assert synth.deleted

    def test_driver_raises(self, synth: FakeSynth, soundfont: Path) -> None:
        synth.start_error = RuntimeError("driver broke")
        system = AudioSystem(soundfont, audio_driver="alsa")
        with pytest.raises(AudioError, match="alsa.*driver broke"):
            system.set_up()
        assert_not_initialized(system)
        assert synth.deleted

    def test_soundfont_rejected(self, synth: FakeSynth, soundfont: Path) -> None:
        synth.loaded_id = -1
        system = AudioSystem(soundfont)
        with pytest.raises(AudioError, match="test.sf2"):
            system.set_up()
        assert_not_initialized(system)
        assert synth.deleted

    def test_soundfont_raises(self, synth: FakeSynth, soundfont: Path) -> None:
        synth.load_error = RuntimeError("load broke")
        system = AudioSystem(soundfont)
        with pytest.raises(AudioError, match="load broke"):
            system.set_up()
        assert_not_initialized(system)
        assert synth.deleted


class TestOptionalSound:
    def test_game_can_continue_without_sound(self, synth: FakeSynth, soundfont: Path) -> None:
        synth.driver_starts = False
        system = AudioSystem()
        system.set_up()
        with pytest.raises(AudioError):
            system.initialize(soundfont)

        # None of these should fail when there is no sound
        system.register_instrument(
            MidiInstrument(id="drum", midi_program=0, midi_channel=9, default_note=36))
        system.play_instrument("drum", 100.0)
        system.update(0.1)
        system.tear_down()

    def test_can_retry_after_failure(self, synth: FakeSynth, soundfont: Path) -> None:
        synth.driver_starts = False
        system = AudioSystem()
        with pytest.raises(AudioError):
            system.initialize(soundfont)
        synth.driver_starts = True
        system.initialize(soundfont)
        assert system.is_initialized()


class TestImport:
    def test_imports_without_fluidsynth(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Games without sound must be able to import the engine without it."""
        # None makes Python raise ImportError, as pyfluidsynth does when it cannot
        # find the library
        monkeypatch.setitem(sys.modules, "fluidsynth", None)
        module = _load_copy_of_audio_system()
        assert not module.AudioSystem.is_available()
        assert module.AudioSystem.get_availability_error()


def _load_copy_of_audio_system() -> ModuleType:
    """
    Load audio_system again under another name.

    Reloading it in place would replace its classes for every other test.
    """
    spec = importlib.util.spec_from_file_location("audio_system_copy", audio_system.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
