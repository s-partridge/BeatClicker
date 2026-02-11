"""
Core game logic for BeatClicker.

This module contains the game logic layer, which is independent of PyGame
and can be unit tested without a display.

Classes:
- ClickResult: Enum representing the result of a click evaluation
- BeatTracker: Central timing authority managing tempo and beat evaluation
- ChainTracker: Tracks consecutive successful clicks
- CurrencyManager: Manages note currency
"""

from beatclicker.core.beat_tracker import BeatTracker, ClickResult
from beatclicker.core.chain_tracker import ChainTracker
from beatclicker.core.currency_manager import CurrencyManager

__all__ = [
    "BeatTracker",
    "ClickResult",
    "ChainTracker",
    "CurrencyManager",
]
