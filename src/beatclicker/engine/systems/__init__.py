"""
Engine systems - reusable infrastructure components.

Classes:
    EventDispatcher: Pub/sub event system for decoupled communication
    WindowSystem: PyGame window management
    RenderSystem: Draws the scene and UI each frame
    InputSystem: Publishes named actions for bound input
    AudioSystem: FluidSynth audio synthesis
    MidiInstrument: MIDI configuration for instrument sounds
"""

from beatclicker.engine.systems.event_dispatcher import EventDispatcher
from beatclicker.engine.systems.window_system import WindowSystem
from beatclicker.engine.systems.render_system import RenderSystem
from beatclicker.engine.systems.input_system import ActionPhase, InputAction, InputSystem
from beatclicker.engine.systems.audio_system import AudioSystem
from beatclicker.engine.systems.midi_instrument import MidiInstrument

__all__ = [
    "EventDispatcher",
    "WindowSystem",
    "RenderSystem",
    "ActionPhase",
    "InputAction",
    "InputSystem",
    "AudioSystem",
    "MidiInstrument",
]
