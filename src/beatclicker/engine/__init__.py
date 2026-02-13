"""
BeatClicker game engine infrastructure.

This package contains reusable engine components that could work for any game.
The engine manages systems (infrastructure) and actors (game entities) through
a central Engine singleton that runs the main loop.

Classes:
    System: ABC for infrastructure components
    Actor: ABC for game entities with behavior
"""

from beatclicker.engine.system import System
from beatclicker.engine.actor import Actor

__all__ = ["System", "Actor"]
