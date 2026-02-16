"""
Main game class and loop for BeatClicker.

This module contains the Game class which manages the PyGame window,
event handling, core game logic, and rendering of all UI components.

Classes:
- Game: Main game controller and loop manager
"""

from typing import Dict, List, Set

import pygame

from beatclicker.core import config
from beatclicker.core import (
    Beat, ChainTracker, ClickResult,
    load_catalog, SaveManager, Store
)
from beatclicker.core.instrument import Instrument
from beatclicker.core.player_state import PlayerState
from beatclicker.core.music_controller import MusicController
# Keep InstrumentType temporarily for pattern manager compatibility
from beatclicker.core.instrument_manager import InstrumentType
from beatclicker.ui.components import Component
from beatclicker.ui.currency_display import CurrencyDisplay
from beatclicker.ui.beat_icon import BeatIcon
from beatclicker.ui.tempo_bar import TempoBar
from beatclicker.ui.store_panel import StorePanel
from beatclicker.ui.menu_tab import MenuTab
from beatclicker.ui.calibration_panel import CalibrationPanel
from beatclicker.ui.chain_display import ChainDisplay
from beatclicker.engine.components.broadcaster import Broadcaster
from beatclicker.engine.components.listener import Listener
from beatclicker.engine import engine
from beatclicker.engine.systems.window_system import WindowSystem
from beatclicker.engine.systems.audio_system import AudioSystem
from beatclicker.engine.widgets.widgets import Panel


# Window dimensions
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE = "BeatClicker"

# Frame rate
TARGET_FPS = 60

# Color palette
COLOR_BACKGROUND = (26, 26, 46)  # #1a1a2e - dark navy

# Game settings
DEFAULT_BPM = 120.0
BASE_NOTES_PER_CLICK = 1

# Timing multipliers
PERFECT_MULTIPLIER = 3.0
GOOD_MULTIPLIER = 2.0

# Mapping from instrument IDs to InstrumentType (for pattern manager)
INSTRUMENT_ID_TO_TYPE: Dict[str, InstrumentType] = {
    "drum": InstrumentType.DRUM,
    "trumpet": InstrumentType.TRUMPET,
    "violin": InstrumentType.VIOLIN,
}


class Game:
    """
    Main game setup and configuration for BeatClicker.

    Game creates and registers systems and actors with the Engine, sets up
    the UI widget tree, and then delegates to engine.run() for the main loop.
    The Engine owns all lifecycle management (events, updates, rendering).

    Systems
    =======

    :ivar window_system: PyGame window management
    :vartype window_system: WindowSystem
    :ivar audio_system: Real-time audio synthesis
    :vartype audio_system: AudioSystem

    Actors
    ======

    :ivar store: Instrument pricing and purchase transactions
    :vartype store: Store
    :ivar music_state: Runtime musical state (timing, patterns)
    :vartype music_state: MusicController
    :ivar chain_tracker: Tracks consecutive successful clicks (session)
    :vartype chain_tracker: ChainTracker

    State and Data
    ==============

    :ivar catalog: Static instrument definitions
    :vartype catalog: Dict[str, Instrument]
    :ivar player_state: Persistent player data (SAVED)
    :vartype player_state: PlayerState
    :ivar save_manager: Handles saving and loading player state
    :vartype save_manager: SaveManager

    UI Widgets
    ==========

    :ivar currency_display: Displays current notes currency
    :vartype currency_display: CurrencyDisplay
    :ivar beat_icon: The central clickable beat indicator
    :vartype beat_icon: BeatIcon
    :ivar chain_display: Displays current combo chain
    :vartype chain_display: ChainDisplay
    :ivar tempo_bar: Visual beat timing indicator
    :vartype tempo_bar: TempoBar
    :ivar store_panel: Instrument purchase interface
    :vartype store_panel: StorePanel
    :ivar menu_tab: Save/load menu
    :vartype menu_tab: MenuTab
    :ivar calibration_panel: BPM and offset calibration controls
    :vartype calibration_panel: CalibrationPanel

    Event Broadcasting
    ==================

    :ivar broadcaster: Component for publishing game state events
    :vartype broadcaster: Broadcaster
    :ivar listener: Component for subscribing to actor events
    :vartype listener: Listener
    """

    def __init__(self) -> None:
        """
        Initialize the game window, core objects, and UI components.
        """
        # Create and register WindowSystem
        self.window_system = WindowSystem(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE)
        engine.register_system(self.window_system)

        # Load static game data
        self.catalog: Dict[str, Instrument] = load_catalog()

        # Initialize player state (persisted)
        self.player_state = PlayerState()

        # Initialize save manager and load existing save
        self.save_manager = SaveManager(self.player_state)
        self.save_manager.load(config.DEFAULT_SAVE_PATH)

        # Create and register Store actor
        self.store = Store(self.player_state, self.catalog)
        engine.register_actor(self.store)

        # Initialize music state (runtime, not saved)
        # Pass calibration offset from player state
        self.music_state = MusicController(
            bpm=DEFAULT_BPM,
            calibration_offset=self.player_state.calibration_offset
        )
        engine.register_actor(self.music_state)

        # Session state (resets each session)
        self.chain_tracker = ChainTracker()
        engine.register_actor(self.chain_tracker)

        # Create and register AudioSystem (manual initialization, no soundfont in constructor)
        self.audio_system = AudioSystem()
        engine.register_system(self.audio_system)
        self._set_up_audio()

        # Initialize broadcaster for game state events
        dispatcher = engine.event_dispatcher
        self.broadcaster = Broadcaster(dispatcher)

        # Initialize listener for actor events
        self.listener = Listener(dispatcher)
        self.listener.subscribe("beat_resolved", self._on_beat_resolve)

        # Initialize UI and pass root widget to WindowSystem
        root_panel = self._set_up_components()
        self.window_system.set_root(root_panel)

    def _set_up_components(self) -> Panel:
        """
        Create and position all UI components within a root panel.

        :returns: Root panel containing all UI widgets
        :rtype: Panel
        """
        # Create root panel covering the entire window
        root_panel = Panel(
            position=(0, 0),
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            bg_color=COLOR_BACKGROUND,
            border_color=None
        )

        # Currency display in top-left
        self.currency_display = CurrencyDisplay(
            position=(20, 20),
            player_state=self.player_state,
            catalog=self.catalog
        )
        root_panel.add_child(self.currency_display)

        # Beat icon in center
        center_x = WINDOW_WIDTH // 2
        center_y = WINDOW_HEIGHT // 2 - 40
        self.beat_icon = BeatIcon(
            position=(center_x, center_y),
            on_click=self._on_beat_click
        )
        root_panel.add_child(self.beat_icon)

        # Chain display above beat icon
        self.chain_display = ChainDisplay(
            position=(center_x, center_y - 130)
        )
        root_panel.add_child(self.chain_display)

        # Tempo bar below beat icon
        tempo_bar_width = 400
        tempo_bar_x = center_x - tempo_bar_width // 2
        tempo_bar_y = center_y + 120
        self.tempo_bar = TempoBar(
            position=(tempo_bar_x, tempo_bar_y),
            width=tempo_bar_width,
            height=20,
            get_beats=self.music_state.get_beats,
            get_beat_interval_ms=lambda: self.music_state.beat_interval_ms,
            get_early_window_ms=lambda: self.music_state.early_window_ms,
            get_late_window_ms=lambda: self.music_state.late_window_ms,
            get_perfect_window_ms=lambda: self.music_state.perfect_window_ms
        )
        root_panel.add_child(self.tempo_bar)

        # Store panel on right side
        store_width = 250
        store_height = 400
        store_x = WINDOW_WIDTH - store_width - 20
        store_y = (WINDOW_HEIGHT - store_height) // 2
        self.store_panel = StorePanel(
            position=(store_x, store_y),
            width=store_width,
            height=store_height,
            catalog=self.catalog,
            player_state=self.player_state,
            on_purchase=self._on_instrument_purchase
        )
        root_panel.add_child(self.store_panel)

        # Menu tab in top-right
        self.menu_tab = MenuTab(
            position=(WINDOW_WIDTH - 60, 20),
            on_save=self._on_menu_save,
            on_load=self._on_menu_load
        )
        root_panel.add_child(self.menu_tab)

        # Calibration panel in bottom-left (for testing)
        self.calibration_panel = CalibrationPanel(
            position=(20, WINDOW_HEIGHT - 140),
            width=170,
            height=130,
            get_bpm=self.music_state.get_bpm,
            set_bpm=self.music_state.set_bpm,
            get_offset=self.music_state.get_offset,
            set_offset=self._set_calibration_offset,
            get_scroll=self.tempo_bar.get_beats_visible,
            set_scroll=self.tempo_bar.set_beats_visible
        )
        root_panel.add_child(self.calibration_panel)

        return root_panel

    def _set_calibration_offset(self, offset_ms: float) -> None:
        """
        Set the calibration offset in both music state and player state.

        Updates both the runtime music state and the persistent player
        state so the offset is saved.

        :param offset_ms: Calibration offset in milliseconds
        :type offset_ms: float
        """
        self.music_state.set_offset(offset_ms)
        self.player_state.calibration_offset = offset_ms

    def _set_up_audio(self) -> None:
        """
        Initialize the audio system with the soundfont.

        Attempts to load the soundfont and initialize audio playback.
        If initialization fails, the game continues without audio.
        """
        if not AudioSystem.is_available():
            print("[Game] Audio disabled: FluidSynth library not available.")
            error = AudioSystem.get_availability_error()
            if error:
                print(f"[Game] Details: {error}")
            return

        if not self.audio_system.initialize(config.SOUNDFONT_PATH):
            print("[Game] Audio disabled: Failed to initialize audio system.")
            return

        # Register instruments with the audio system
        for instrument in self.catalog.values():
            self.audio_system.register_instrument(instrument.midi)

        print("[Game] Audio system ready.")

    def _on_beat_click(self) -> None:
        """
        Handle a click on the beat icon.

        Evaluate timing through MusicController, update chain, and award notes
        based on the result.
        """
        result = self.music_state.evaluate_click()
        self.chain_tracker.on_click_result(result)

        # Calculate notes earned based on result
        if result == ClickResult.PERFECT:
            multiplier = PERFECT_MULTIPLIER * self.chain_tracker.get_multiplier()
            self.player_state.add_notes(BASE_NOTES_PER_CLICK, multiplier)
            self.broadcaster.publish("notes_changed", notes=self.player_state.notes)
        elif result == ClickResult.GOOD:
            multiplier = GOOD_MULTIPLIER * self.chain_tracker.get_multiplier()
            self.player_state.add_notes(BASE_NOTES_PER_CLICK, multiplier)
            self.broadcaster.publish("notes_changed", notes=self.player_state.notes)
        # EARLY, LATE, BLOCKED earn nothing

    def _on_beat_resolve(self, beat: Beat,
                         had_successful_click: bool,
                         had_wrong_click: bool,
                         **kwargs) -> None:
        """
        Handle beat_resolved event.

        Award idle notes if the player didn't click wrong.
        Update chain tracker based on click outcome.
        Play instrument sounds for owned instruments.

        :param beat: The resolved beat object
        :type beat: Beat
        :param had_successful_click: Whether a successful click occurred
        :type had_successful_click: bool
        :param had_wrong_click: Whether a wrong click occurred
        :type had_wrong_click: bool
        """
        # Award idle notes only if no wrong click
        idle_income = self.player_state.get_idle_income(self.catalog)
        if not had_wrong_click and idle_income > 0:
            self.player_state.add_notes(idle_income)
            self.broadcaster.publish("notes_changed", notes=self.player_state.notes)

        # Update chain tracker
        self.chain_tracker.on_beat_resolve(had_successful_click, had_wrong_click)

        # Play sounds for owned instruments
        self._play_beat_sounds(beat)

    def _get_owned_instrument_types(self) -> Set[InstrumentType]:
        """
        Get owned instruments as InstrumentType set for pattern manager.

        Temporary bridge between new inventory system and old InstrumentType.

        :returns: Set of owned InstrumentType values
        :rtype: Set[InstrumentType]
        """
        owned: Set[InstrumentType] = set()
        for instrument_id, count in self.player_state.inventory.items():
            if count > 0:
                instrument_type = INSTRUMENT_ID_TO_TYPE.get(instrument_id)
                if instrument_type:
                    owned.add(instrument_type)
        return owned

    def _play_beat_sounds(self, beat: Beat) -> None:
        """
        Play sounds for all owned instruments on the beat.

        Uses the pattern manager to generate appropriate notes based on
        beat position and owned instruments. Drums follow rhythmic patterns
        while melodic instruments play harmonically correct chord tones.

        :param beat: The beat that triggered this sound event
        :type beat: Beat
        """
        if not self.audio_system.is_initialized():
            return

        # Get owned instruments as InstrumentType set
        owned = self._get_owned_instrument_types()

        if not owned:
            return

        # Get notes from pattern manager
        beat_notes = self.music_state.pattern_manager.get_notes_for_beat(
            beat.beat_id, owned
        )

        # Note duration: slightly less than beat interval for separation
        duration_ms = self.music_state.beat_interval_ms * 0.8

        # Play drum hits
        for drum_hit in beat_notes.drum_hits:
            self.audio_system.play_instrument(
                "drum",
                duration_ms,
                note=drum_hit.note,
                velocity=drum_hit.velocity
            )

        # Play melodic notes
        # Assign notes to instruments in order: lead first, then harmonies
        melodic_instruments = ["trumpet", "violin"]
        for i, melodic_note in enumerate(beat_notes.melodic_notes):
            if i < len(melodic_instruments):
                self.audio_system.play_instrument(
                    melodic_instruments[i],
                    duration_ms,
                    note=melodic_note.note,
                    velocity=melodic_note.velocity
                )

    def _on_instrument_purchase(self, instrument_id: str) -> None:
        """
        Handle purchase of an instrument.

        Spend notes and add the instrument to the player's inventory.
        Publishes notes_changed and inventory_changed events.

        :param instrument_id: The instrument ID to purchase
        :type instrument_id: str
        """
        cost = self.player_state.get_instrument_cost(instrument_id, self.catalog)
        if self.player_state.spend_notes(cost):
            self.player_state.purchase_instrument(instrument_id)
            self.broadcaster.publish("notes_changed", notes=self.player_state.notes)
            self.broadcaster.publish("inventory_changed", instrument_id=instrument_id)

    def _on_menu_save(self) -> None:
        """
        Handle save button click from menu.
        """
        self.save_manager.save(config.DEFAULT_SAVE_PATH)

    def _on_menu_load(self) -> None:
        """
        Handle load button click from menu.
        """
        self.save_manager.load(config.DEFAULT_SAVE_PATH)
        # Update music state calibration from loaded player state
        self.music_state.set_offset(self.player_state.calibration_offset)

    def run(self) -> None:
        """
        Run the main game loop.

        Engine owns the loop and handles events, updates, and rendering.
        Saves game state on exit.
        """
        engine.run()

        # Cleanup on exit
        self.save_manager.save(config.DEFAULT_SAVE_PATH)

    def _handle_events(self) -> None:
        """
        Process all pending PyGame events.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False

            # Pass events to all components
            for component in self.components:
                component.handle_event(event)

    def _update(self, dt: int) -> None:
        """
        Update core objects and all component states.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        # Update music state (beat timing)
        self.music_state.update(dt)

        # Update audio (handle note expiration)
        # AudioSystem expects dt in seconds
        self.audio_system.update(dt / 1000.0)

        # Update UI components
        for component in self.components:
            component.update(dt)

    def _render(self) -> None:
        """
        Render all components to the screen.
        """
        self.screen.fill(COLOR_BACKGROUND)

        for component in self.components:
            component.draw(self.screen)

        pygame.display.flip()
