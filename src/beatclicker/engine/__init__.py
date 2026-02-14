"""
Game engine infrastructure.

This package contains reusable engine components that could work for any game.
The engine manages systems (infrastructure) and actors (game entities) through
a central Engine singleton that runs the main loop.

Classes:
    Engine: Main loop runner with system and actor registries
    System: ABC for infrastructure components
    Actor: ABC for game entities with behavior
    Component: Base for composable functionality
    Widget: ABC for UI elements

Entry Point:
    engine: Module-level Engine singleton

Subpackages:
    widgets: Widget hierarchy (Widget, Container, ReadOnlyView, Label, Panel, Button)
    systems: Engine systems (EventDispatcher, WindowSystem, AudioSystem)
    components: Composable functionality (Broadcaster, Listener)
"""

from beatclicker.engine.engine import Engine, engine
from beatclicker.engine.system import System
from beatclicker.engine.actor import Actor
from beatclicker.engine.component import Component
from beatclicker.engine.widgets import Widget

__all__ = ["Engine", "engine", "System", "Actor", "Component", "Widget"]
