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
"""

from beatclicker.core.beat import Beat, BeatState
from beatclicker.core.beat_tracker import BeatTracker, ClickResult
from beatclicker.core.chain_tracker import ChainTracker
from beatclicker.core.currency_manager import CurrencyManager

__all__ = [
    "Beat",
    "BeatState",
    "BeatTracker",
    "ClickResult",
    "ChainTracker",
    "CurrencyManager",
]
