"""
UI components for BeatClicker.

This module contains reusable UI components and game-specific widgets
built on PyGame.

Classes:
- Label: Simple text display component
- Panel: Container component with background
- Button: Clickable button component
- CurrencyDisplay: Shows current note count
- BeatIcon: Central clickable beat indicator
- TempoBar: Animated tempo progress bar
- StorePanel: Right-side store interface
- MenuTab: Top-right menu button
- CalibrationPanel: Debug panel for tempo and offset controls
"""

from beatclicker.ui.components import Label, Panel, Button
from beatclicker.ui.currency_display import CurrencyDisplay
from beatclicker.ui.beat_icon import BeatIcon
from beatclicker.ui.tempo_bar import TempoBar
from beatclicker.ui.store_panel import StorePanel
from beatclicker.ui.menu_tab import MenuTab
from beatclicker.ui.calibration_panel import CalibrationPanel

__all__ = [
    "Label",
    "Panel",
    "Button",
    "CurrencyDisplay",
    "BeatIcon",
    "TempoBar",
    "StorePanel",
    "MenuTab",
    "CalibrationPanel",
]
