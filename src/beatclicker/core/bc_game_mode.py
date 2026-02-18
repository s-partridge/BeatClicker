"""
BeatClicker game mode.

This module contains BCGameMode, the concrete GameMode implementation for
BeatClicker. It owns all game elements — managers, controllers, and widgets —
and manages their lifecycle within the game session.

Classes:
    BCGameMode: Concrete GameMode for the BeatClicker gameplay session
"""

from typing import Dict, Optional

from beatclicker.core import config
from beatclicker.core.catalog import load_catalog
from beatclicker.core.instrument import Instrument
from beatclicker.core.player_state import PlayerState
from beatclicker.core.save_manager import SaveManager
from beatclicker.core.music_controller import MusicController
from beatclicker.core.store import Store
from beatclicker.core.chain_tracker import ChainTracker
from beatclicker.core.player_controller import PlayerController
from beatclicker.engine import engine
from beatclicker.engine.game_mode import GameMode
from beatclicker.engine.systems.window_system import WindowSystem
from beatclicker.engine.widgets.widgets import Panel
from beatclicker.ui.currency_display import CurrencyDisplay
from beatclicker.ui.beat_icon import BeatIcon
from beatclicker.ui.chain_display import ChainDisplay
from beatclicker.ui.tempo_bar import TempoBar
from beatclicker.ui.store_panel import StorePanel
from beatclicker.ui.menu_tab import MenuTab
from beatclicker.ui.calibration_panel import CalibrationPanel
from beatclicker.engine.widgets.widget import Z_BACKGROUND, Z_CONTENT, Z_OVERLAY, Z_PANEL, Z_MENU


# Game settings
DEFAULT_BPM = 120.0

# Color palette
COLOR_BACKGROUND = (26, 26, 46)  # #1a1a2e - dark navy


class BCGameMode(GameMode):
    """
    Concrete GameMode for the BeatClicker gameplay session.

    Owns and manages all game elements: managers (MusicController, Store,
    ChainTracker), controllers (PlayerController), and the widget tree rooted
    at a full-screen Panel. All game logic, state, and rendering live here.

    State and Data
    ==============

    :ivar catalog: Static instrument definitions
    :vartype catalog: Dict[str, Instrument]
    :ivar player_state: Persistent player data (notes, inventory, calibration)
    :vartype player_state: PlayerState
    :ivar save_manager: Handles saving and loading player state
    :vartype save_manager: SaveManager

    Managers
    ========

    :ivar music_controller: Beat timing and pattern coordination
    :vartype music_controller: MusicController
    :ivar store: Instrument pricing and purchase transactions
    :vartype store: Store
    :ivar chain_tracker: Consecutive click chain and multiplier
    :vartype chain_tracker: ChainTracker

    Controllers
    ===========

    :ivar player_controller: User input handling
    :vartype player_controller: PlayerController

    Widgets
    =======

    :ivar root_panel: Full-screen root panel containing all UI elements
    :vartype root_panel: Panel
    """

    def __init__(self, catalog: Optional[Dict[str, Instrument]] = None) -> None:
        """
        Initialize the game mode with an optional pre-loaded catalog.

        If catalog is not provided, it is loaded from config in _on_enter().

        :param catalog: Pre-loaded instrument catalog, or None to load lazily.
        :type catalog: Dict[str, Instrument] or None
        """
        super().__init__()
        self._initial_catalog: Optional[Dict[str, Instrument]] = catalog

    def _on_enter(self) -> None:
        """
        Create and register all game elements for the gameplay session.

        Initializes player state, loads save data, creates all managers
        and controllers, builds the widget tree, and registers everything
        with the game mode.
        """
        # Static data and persistent state
        self.catalog: Dict[str, Instrument] = (
            self._initial_catalog if self._initial_catalog is not None
            else load_catalog()
        )
        self.player_state = PlayerState()
        self.save_manager = SaveManager(self.player_state)
        self.save_manager.load(config.DEFAULT_SAVE_PATH)

        # Managers and controllers (registered for update traversal)
        self.music_controller = MusicController(
            bpm=DEFAULT_BPM,
            calibration_offset=self.player_state.calibration_offset
        )
        self.store = Store(self.player_state, self.catalog)
        self.chain_tracker = ChainTracker()
        self.player_controller = PlayerController(
            self.player_state,
            self.music_controller,
            self.chain_tracker,
            self.catalog
        )

        self.register_element(self.music_controller)
        self.register_element(self.store)
        self.register_element(self.chain_tracker)
        self.register_element(self.player_controller)

        # Widget tree (registered as the single renderable element)
        window_system: WindowSystem = engine.get_system_by_name("WindowSystem")
        width = window_system.width
        height = window_system.height

        self.root_panel = Panel(
            position=(0, 0),
            width=width,
            height=height,
            bg_color=COLOR_BACKGROUND,
            border_color=None,
            z_index=Z_BACKGROUND
        )

        self._build_ui(width, height)
        self.register_element(self.root_panel)

    def _on_exit(self) -> None:
        """
        Save player state before the session ends.
        """
        self.save_manager.save(config.DEFAULT_SAVE_PATH)

    def _build_ui(self, width: int, height: int) -> None:
        """
        Create and arrange all UI widgets within the root panel.

        :param width: Window width in pixels
        :type width: int
        :param height: Window height in pixels
        :type height: int
        """
        center_x = width // 2
        center_y = height // 2 - 40

        # Currency display in top-left
        currency_display = CurrencyDisplay(
            position=(20, 20),
            player_state=self.player_state,
            catalog=self.catalog,
            z_index=Z_OVERLAY
        )
        self.root_panel.add_child(currency_display)

        # Beat icon in center
        beat_icon = BeatIcon(
            position=(center_x, center_y),
            on_click=self.player_controller.handle_click,
            z_index=Z_CONTENT
        )
        self.root_panel.add_child(beat_icon)

        # Chain display above beat icon
        chain_display = ChainDisplay(
            position=(center_x, center_y - 130),
            z_index=Z_OVERLAY
        )
        self.root_panel.add_child(chain_display)

        # Tempo bar below beat icon
        tempo_bar_width = 400
        tempo_bar_x = center_x - tempo_bar_width // 2
        tempo_bar_y = center_y + 120
        tempo_bar = TempoBar(
            position=(tempo_bar_x, tempo_bar_y),
            width=tempo_bar_width,
            height=20,
            get_beats=self.music_controller.get_beats,
            get_beat_interval=self._get_beat_interval,
            get_early_window=self._get_early_window,
            get_late_window=self._get_late_window,
            get_perfect_window=self._get_perfect_window,
            z_index=Z_CONTENT
        )
        self.root_panel.add_child(tempo_bar)

        # Store panel on right side
        store_width = 250
        store_height = 400
        store_x = width - store_width - 20
        store_y = (height - store_height) // 2
        store_panel = StorePanel(
            position=(store_x, store_y),
            width=store_width,
            height=store_height,
            catalog=self.catalog,
            player_state=self.player_state,
            on_purchase=self.store.purchase,
            z_index=Z_PANEL
        )
        self.root_panel.add_child(store_panel)

        # Menu tab in top-right
        menu_tab = MenuTab(
            position=(width - 60, 20),
            on_save=self._on_menu_save,
            on_load=self._on_menu_load,
            z_index=Z_MENU
        )
        self.root_panel.add_child(menu_tab)

        # Calibration panel in bottom-left
        calibration_panel = CalibrationPanel(
            position=(20, height - 140),
            width=170,
            height=130,
            get_bpm=self.music_controller.get_bpm,
            set_bpm=self.music_controller.set_bpm,
            get_offset=self.music_controller.get_offset,
            set_offset=self._set_calibration_offset,
            get_scroll=tempo_bar.get_beats_visible,
            set_scroll=tempo_bar.set_beats_visible,
            z_index=Z_CONTENT
        )
        self.root_panel.add_child(calibration_panel)

    def _get_beat_interval(self) -> float:
        """
        Get the current beat interval from the music controller.

        :returns: Beat interval in seconds
        :rtype: float
        """
        return self.music_controller.beat_interval

    def _get_early_window(self) -> float:
        """
        Get the early click window from the music controller.

        :returns: Early window in seconds
        :rtype: float
        """
        return self.music_controller.early_window

    def _get_late_window(self) -> float:
        """
        Get the late click window from the music controller.

        :returns: Late window in seconds
        :rtype: float
        """
        return self.music_controller.late_window

    def _get_perfect_window(self) -> float:
        """
        Get the perfect click window from the music controller.

        :returns: Perfect window in seconds
        :rtype: float
        """
        return self.music_controller.perfect_window

    def _set_calibration_offset(self, offset_ms: float) -> None:
        """
        Set calibration offset in both the music controller and player state.

        :param offset_ms: Calibration offset in milliseconds
        :type offset_ms: float
        """
        self.music_controller.set_offset(offset_ms)
        self.player_state.calibration_offset = offset_ms

    def _on_menu_save(self) -> None:
        """Handle save button click from menu."""
        self.save_manager.save(config.DEFAULT_SAVE_PATH)

    def _on_menu_load(self) -> None:
        """Handle load button click from menu."""
        self.save_manager.load(config.DEFAULT_SAVE_PATH)
        self.music_controller.set_offset(self.player_state.calibration_offset)
