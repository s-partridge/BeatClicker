"""
Main game setup for BeatClicker.

This module contains the Game class, which creates and registers all systems
and actors with the Engine, builds the UI widget tree, and starts the loop.

Classes:
- Game: Setup-only class that wires together all game components
"""

from typing import Dict

from beatclicker.core import config
from beatclicker.core import (
    ChainTracker, load_catalog, SaveManager, Store, PlayerController
)
from beatclicker.core.instrument import Instrument
from beatclicker.core.player_state import PlayerState
from beatclicker.core.music_controller import MusicController
from beatclicker.ui.currency_display import CurrencyDisplay
from beatclicker.ui.beat_icon import BeatIcon
from beatclicker.ui.tempo_bar import TempoBar
from beatclicker.ui.store_panel import StorePanel
from beatclicker.ui.menu_tab import MenuTab
from beatclicker.ui.calibration_panel import CalibrationPanel
from beatclicker.ui.chain_display import ChainDisplay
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


class Game:
    """
    Main game setup and configuration for BeatClicker.

    Game creates and registers systems and actors with the Engine, sets up
    the UI widget tree, and delegates to engine.run() for the main loop.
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
    :ivar player_controller: Handles user input and coordinates actors
    :vartype player_controller: PlayerController

    State and Data
    ==============

    :ivar catalog: Static instrument definitions
    :vartype catalog: Dict[str, Instrument]
    :ivar player_state: Persistent player data (SAVED)
    :vartype player_state: PlayerState
    :ivar save_manager: Handles saving and loading player state
    :vartype save_manager: SaveManager
    """

    def __init__(self) -> None:
        """
        Initialize game systems, actors, state, and UI widget tree.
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

        # Register AudioSystem before actors so actors can look it up in set_up()
        self.audio_system = AudioSystem()
        engine.register_system(self.audio_system)

        # Create and register actors
        self.store = Store(self.player_state, self.catalog)
        engine.register_actor(self.store)

        self.music_state = MusicController(
            bpm=DEFAULT_BPM,
            calibration_offset=self.player_state.calibration_offset
        )
        engine.register_actor(self.music_state)

        self.chain_tracker = ChainTracker()
        engine.register_actor(self.chain_tracker)

        self.player_controller = PlayerController(self.player_state, self.catalog)
        engine.register_actor(self.player_controller)

        # Initialize audio after all registrations are complete
        self._set_up_audio()

        # Build UI widget tree
        root_panel = self._set_up_components()
        self.window_system.set_root(root_panel)

    def _set_up_components(self) -> Panel:
        """
        Create and position all UI components within a root panel.

        :returns: Root panel containing all UI widgets
        :rtype: Panel
        """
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
            on_click=self.player_controller.handle_click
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
            get_beat_interval=lambda: self.music_state.beat_interval,
            get_early_window=lambda: self.music_state.early_window,
            get_late_window=lambda: self.music_state.late_window,
            get_perfect_window=lambda: self.music_state.perfect_window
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
            on_purchase=self.store.purchase
        )
        root_panel.add_child(self.store_panel)

        # Menu tab in top-right
        self.menu_tab = MenuTab(
            position=(WINDOW_WIDTH - 60, 20),
            on_save=self._on_menu_save,
            on_load=self._on_menu_load
        )
        root_panel.add_child(self.menu_tab)

        # Calibration panel in bottom-left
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

        :param offset_ms: Calibration offset in milliseconds
        :type offset_ms: float
        """
        self.music_state.set_offset(offset_ms)
        self.player_state.calibration_offset = offset_ms

    def _set_up_audio(self) -> None:
        """
        Initialize the audio system with the soundfont.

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

        for instrument in self.catalog.values():
            self.audio_system.register_instrument(instrument.midi)

        print("[Game] Audio system ready.")

    def _on_menu_save(self) -> None:
        """Handle save button click from menu."""
        self.save_manager.save(config.DEFAULT_SAVE_PATH)

    def _on_menu_load(self) -> None:
        """Handle load button click from menu."""
        self.save_manager.load(config.DEFAULT_SAVE_PATH)
        self.music_state.set_offset(self.player_state.calibration_offset)

    def run(self) -> None:
        """
        Run the main game loop.

        Engine owns the loop and handles events, updates, and rendering.
        Saves game state on exit.
        """
        engine.run()
        self.save_manager.save(config.DEFAULT_SAVE_PATH)
