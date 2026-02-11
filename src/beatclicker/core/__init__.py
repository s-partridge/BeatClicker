"""
Core game logic for BeatClicker.

This module contains the game logic layer, which is independent of PyGame
and can be unit tested without a display.

Classes:
- Beat: An individual beat object with position and state
- BeatState: Enum representing beat lifecycle states
- ClickResult: Enum representing the result of a click evaluation
- BeatTracker: Central timing authority managing beats and evaluation
- ChainTracker: Tracks consecutive successful clicks
- CurrencyManager: Manages note currency
- InstrumentType: Enum of available instrument types
- InstrumentManager: Tracks owned instruments and calculates idle income
- SaveManager: Handles saving and loading game state
"""

from beatclicker.core.beat import Beat, BeatState
from beatclicker.core.beat_tracker import BeatTracker, ClickResult
from beatclicker.core.chain_tracker import ChainTracker
from beatclicker.core.currency_manager import CurrencyManager
from beatclicker.core.instrument_manager import InstrumentManager, InstrumentType
from beatclicker.core.save_manager import SaveManager

__all__ = [
    "Beat",
    "BeatState",
    "BeatTracker",
    "ClickResult",
    "ChainTracker",
    "CurrencyManager",
    "InstrumentManager",
    "InstrumentType",
    "SaveManager",
]
