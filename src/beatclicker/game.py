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
    AudioManager, Beat, ChainTracker, ClickResult, InstrumentVoice,
    load_catalog, SaveManager
)
from beatclicker.core.instrument import Instrument
from beatclicker.core.player_state import PlayerState
from beatclicker.core.music_state import MusicState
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
    Main game controller managing the window, core logic, and UI components.

    The Game class owns the PyGame display surface, core game objects
    (PlayerState, MusicState, ChainTracker), and all UI components.
    It runs the main game loop: handle events, update state, render, tick.

    Core Objects
    ============

    :ivar catalog: Static instrument definitions
    :vartype catalog: Dict[str, Instrument]
    :ivar player_state: Persistent player data (SAVED)
    :vartype player_state: PlayerState
    :ivar music_state: Runtime musical state (timing, patterns)
    :vartype music_state: MusicState
    :ivar chain_tracker: Tracks consecutive successful clicks (session)
    :vartype chain_tracker: ChainTracker
    :ivar save_manager: Handles saving and loading player state
    :vartype save_manager: SaveManager
    :ivar audio_manager: Real-time audio synthesis
    :vartype audio_manager: AudioManager

    PyGame Objects
    ==============

    :ivar screen: The main PyGame display surface
    :vartype screen: pygame.Surface
    :ivar clock: PyGame clock for frame rate control
    :vartype clock: pygame.Clock
    :ivar running: Whether the game loop should continue
    :vartype running: bool

    UI Components
    =============

    :ivar components: List of all UI components
    :vartype components: List[Component]
    :ivar beat_icon: The central clickable beat indicator
    :vartype beat_icon: BeatIcon
    """

    def __init__(self) -> None:
        """
        Initialize the game window, core objects, and UI components.
        """
        self.screen: pygame.Surface = pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT)
        )
        pygame.display.set_caption(WINDOW_TITLE)

        self.clock: pygame.time.Clock = pygame.time.Clock()
        self.running: bool = True

        # Load static game data
        self.catalog: Dict[str, Instrument] = load_catalog()

        # Initialize player state (persisted)
        self.player_state = PlayerState()

        # Initialize save manager and load existing save
        self.save_manager = SaveManager(self.player_state)
        self.save_manager.load(config.DEFAULT_SAVE_PATH)

        # Initialize music state (runtime, not saved)
        # Pass calibration offset from player state
        self.music_state = MusicState(
            bpm=DEFAULT_BPM,
            calibration_offset=self.player_state.calibration_offset
        )

        # Session state (resets each session)
        self.chain_tracker = ChainTracker()

        # Initialize audio manager
        self.audio_manager = AudioManager()
        self._set_up_audio()

        # Register beat resolve listener
        self.music_state.register_resolve_listener(self._on_beat_resolve)

        # Initialize UI
        self.components: List[Component] = []
        self._set_up_components()

    def _set_up_components(self) -> None:
        """
        Create and position all UI components.
        """
        # Currency display in top-left
        self.currency_display = CurrencyDisplay(
            surface=self.screen,
            position=(20, 20),
            get_notes=lambda: self.player_state.notes,
            get_income=lambda: self.player_state.get_idle_income(self.catalog)
        )
        self.components.append(self.currency_display)

        # Beat icon in center
        center_x = WINDOW_WIDTH // 2
        center_y = WINDOW_HEIGHT // 2 - 40
        self.beat_icon = BeatIcon(
            surface=self.screen,
            position=(center_x, center_y),
            on_click=self._on_beat_click
        )
        self.components.append(self.beat_icon)

        # Chain display above beat icon
        self.chain_display = ChainDisplay(
            surface=self.screen,
            position=(center_x, center_y - 130),
            get_chain=self.chain_tracker.get_chain,
            get_multiplier=self.chain_tracker.get_multiplier
        )
        self.components.append(self.chain_display)

        # Tempo bar below beat icon
        tempo_bar_width = 400
        tempo_bar_x = center_x - tempo_bar_width // 2
        tempo_bar_y = center_y + 120
        self.tempo_bar = TempoBar(
            surface=self.screen,
            position=(tempo_bar_x, tempo_bar_y),
            width=tempo_bar_width,
            height=20,
            get_beats=self.music_state.get_beats,
            get_beat_interval_ms=lambda: self.music_state.beat_interval_ms,
            get_early_window_ms=lambda: self.music_state.early_window_ms,
            get_late_window_ms=lambda: self.music_state.late_window_ms,
            get_perfect_window_ms=lambda: self.music_state.perfect_window_ms
        )
        self.components.append(self.tempo_bar)

        # Store panel on right side
        store_width = 250
        store_height = 400
        store_x = WINDOW_WIDTH - store_width - 20
        store_y = (WINDOW_HEIGHT - store_height) // 2
        self.store_panel = StorePanel(
            surface=self.screen,
            position=(store_x, store_y),
            width=store_width,
            height=store_height,
            get_instrument_types=self._get_instrument_ids,
            get_instrument_name=self._get_instrument_name,
            get_instrument_cost=self._get_instrument_cost,
            get_instrument_income=self._get_instrument_income,
            get_owned_count=self._get_owned_count,
            can_afford=self.player_state.can_afford,
            on_purchase=self._on_instrument_purchase
        )
        self.components.append(self.store_panel)

        # Menu tab in top-right
        self.menu_tab = MenuTab(
            surface=self.screen,
            position=(WINDOW_WIDTH - 60, 20),
            on_save=self._on_menu_save,
            on_load=self._on_menu_load
        )
        self.components.append(self.menu_tab)

        # Calibration panel in bottom-left (for testing)
        self.calibration_panel = CalibrationPanel(
            surface=self.screen,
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
        self.components.append(self.calibration_panel)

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

    def _get_instrument_ids(self) -> List[str]:
        """
        Return list of all instrument IDs.

        :returns: List of instrument IDs
        :rtype: List[str]
        """
        return list(self.catalog.keys())

    def _get_instrument_name(self, instrument_id: str) -> str:
        """
        Return the display name of an instrument.

        :param instrument_id: The instrument ID
        :type instrument_id: str
        :returns: Display name
        :rtype: str
        """
        instrument = self.catalog.get(instrument_id)
        return instrument.name if instrument else "Unknown"

    def _get_instrument_cost(self, instrument_id: str) -> int:
        """
        Return the current cost to purchase an instrument.

        :param instrument_id: The instrument ID
        :type instrument_id: str
        :returns: Cost in notes
        :rtype: int
        """
        return self.player_state.get_instrument_cost(instrument_id, self.catalog)

    def _get_instrument_income(self, instrument_id: str) -> int:
        """
        Return the income per beat for an instrument.

        :param instrument_id: The instrument ID
        :type instrument_id: str
        :returns: Notes per beat
        :rtype: int
        """
        instrument = self.catalog.get(instrument_id)
        return instrument.income_per_beat if instrument else 0

    def _get_owned_count(self, instrument_id: str) -> int:
        """
        Return the count of owned instruments.

        :param instrument_id: The instrument ID
        :type instrument_id: str
        :returns: Number owned
        :rtype: int
        """
        return self.player_state.get_owned_count(instrument_id)

    def _set_up_audio(self) -> None:
        """
        Initialize the audio system with the soundfont.

        Attempts to load the soundfont and initialize audio playback.
        If initialization fails, the game continues without audio.
        """
        if not AudioManager.is_available():
            print("[Game] Audio disabled: FluidSynth library not available.")
            error = AudioManager.get_availability_error()
            if error:
                print(f"[Game] Details: {error}")
            return

        if not self.audio_manager.initialize(config.SOUNDFONT_PATH):
            print("[Game] Audio disabled: Failed to initialize audio system.")
            return

        print("[Game] Audio system ready.")

    def _on_beat_click(self) -> None:
        """
        Handle a click on the beat icon.

        Evaluate timing through MusicState, update chain, and award notes
        based on the result.
        """
        result = self.music_state.evaluate_click()
        self.chain_tracker.on_click_result(result)

        # Calculate notes earned based on result
        if result == ClickResult.PERFECT:
            multiplier = PERFECT_MULTIPLIER * self.chain_tracker.get_multiplier()
            self.player_state.add_notes(BASE_NOTES_PER_CLICK, multiplier)
        elif result == ClickResult.GOOD:
            multiplier = GOOD_MULTIPLIER * self.chain_tracker.get_multiplier()
            self.player_state.add_notes(BASE_NOTES_PER_CLICK, multiplier)
        # EARLY, LATE, BLOCKED earn nothing

    def _on_beat_resolve(self, beat: Beat,
                         had_successful_click: bool,
                         had_wrong_click: bool) -> None:
        """
        Handle beat resolution (timing window closed).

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
        if not self.audio_manager.is_initialized():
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
            self.audio_manager.play_drum(
                drum_note=drum_hit.note,
                velocity=drum_hit.velocity,
                duration_ms=duration_ms
            )

        # Play melodic notes
        # Assign notes to instruments in order: lead first, then harmonies
        melodic_voices = [InstrumentVoice.TRUMPET, InstrumentVoice.VIOLIN]
        for i, melodic_note in enumerate(beat_notes.melodic_notes):
            if i < len(melodic_voices):
                self.audio_manager.play_note(
                    voice=melodic_voices[i],
                    note=melodic_note.note,
                    velocity=melodic_note.velocity,
                    duration_ms=duration_ms
                )

    def _on_instrument_purchase(self, instrument_id: str) -> None:
        """
        Handle purchase of an instrument.

        Spend notes and add the instrument to the player's inventory.

        :param instrument_id: The instrument ID to purchase
        :type instrument_id: str
        """
        cost = self.player_state.get_instrument_cost(instrument_id, self.catalog)
        if self.player_state.spend_notes(cost):
            self.player_state.purchase_instrument(instrument_id)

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

        Process events, update core and components, render the frame,
        and control frame rate until the user exits. Saves game on exit.
        """
        while self.running:
            dt = self.clock.tick(TARGET_FPS)
            self._handle_events()
            self._update(dt)
            self._render()

        # Cleanup on exit
        self.save_manager.save(config.DEFAULT_SAVE_PATH)
        self.audio_manager.shutdown()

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
        self.audio_manager.update(dt)

        # Update UI components
        for component in self.components:
            component.update(dt)

    def _render(self) -> None:
        """
        Render all components to the screen.
        """
        self.screen.fill(COLOR_BACKGROUND)

        for component in self.components:
            component.draw()

        pygame.display.flip()
