"""
Engine systems - reusable infrastructure components.

Classes:
    EventDispatcher: Pub/sub event system for decoupled communication
    WindowSystem: PyGame window management
    RenderSystem: Draws the scene and UI each frame
    UISystem: Passes input to the UI before anything else sees it
    InputSystem: Publishes named actions for bound input
    PickingSystem: Finds the entity at a point in the world
    AudioSystem: FluidSynth audio synthesis
    AudioError: Raised when audio cannot start
    MidiInstrument: MIDI configuration for instrument sounds
    FramePhase: The phases of a frame that are timed separately
    FrameTimings: Rolling record of recent frames
"""

from beatclicker.engine.systems.event_dispatcher import EventDispatcher
from beatclicker.engine.systems.window_system import WindowSystem
from beatclicker.engine.systems.render_system import RenderSystem
from beatclicker.engine.systems.ui_system import UISystem
from beatclicker.engine.systems.input_system import ActionPhase, InputAction, InputSystem
from beatclicker.engine.systems.picking_system import PickingSystem
from beatclicker.engine.systems.audio_system import AudioError, AudioSystem
from beatclicker.engine.systems.midi_instrument import MidiInstrument
from beatclicker.engine.systems.frame_timings import FramePhase, FrameTimings

__all__ = [
    "EventDispatcher",
    "WindowSystem",
    "RenderSystem",
    "UISystem",
    "ActionPhase",
    "InputAction",
    "InputSystem",
    "PickingSystem",
    "AudioSystem",
    "AudioError",
    "MidiInstrument",
    "FramePhase",
    "FrameTimings",
]
