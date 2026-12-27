"""
Game engine infrastructure.

This package contains reusable engine components that could work for any game.
The engine manages systems (infrastructure) and an active GameMode (game
entities) through a central Engine singleton that runs the main loop.

Classes:
    Engine: Main loop runner with system registry and active GameMode
    System: ABC for infrastructure components
    Entity: ABC for game entities with lifecycle and tree structure
    SceneEntity: Entity with a root TransformComponent
    CameraEntity: SceneEntity whose root transform is a CameraComponent
    Controller: Entity that receives input actions and acts on a target
    GameMode: ABC for game scenes that own Entities
    Scaffold: ABC for bootstrapping the engine with game-specific configuration
    Component: Base for composable functionality
    ObjectState: Lifecycle state of components and entities
    AssetFolders: Ordered list of folders to search for assets
    Widget: ABC for UI elements
    WidgetContext: Entity that owns and renders a Widget subtree

Entry Point:
    engine: Module-level Engine singleton

Subpackages:
    widgets: Widget hierarchy (Widget, Container, ReadOnlyView, Label, Panel, Button)
    systems: Engine systems (EventDispatcher, WindowSystem, RenderSystem, InputSystem,
        AudioSystem)
    components: Composable functionality (Broadcaster, Listener, TransformComponent,
        CameraComponent, DrawComponent, HexGridDrawComponent)
    controllers: Concrete controllers (CameraController, QuitController,
        VisibilityController)
    hex: Hex grid math (HexCoord, OffsetConvention, HexLayout)
    hexmap: Hex map file loading
    math: Math value types (Vec2, Affine2D)
"""

from beatclicker.engine.asset_folders import AssetFolders
from beatclicker.engine.engine import Engine, engine
from beatclicker.engine.system import System
from beatclicker.engine.entity import Entity
from beatclicker.engine.scene_entity import SceneEntity
from beatclicker.engine.camera_entity import CameraEntity
from beatclicker.engine.controller import Controller
from beatclicker.engine.game_mode import GameMode
from beatclicker.engine.scaffold import Scaffold
from beatclicker.engine.component import Component
from beatclicker.engine.object_state import ObjectState
from beatclicker.engine.widgets import Widget
from beatclicker.engine.widgets.widget_context import WidgetContext

__all__ = [
    "AssetFolders",
    "Engine",
    "engine",
    "System",
    "Entity",
    "SceneEntity",
    "CameraEntity",
    "Controller",
    "GameMode",
    "Scaffold",
    "Component",
    "ObjectState",
    "Widget",
    "WidgetContext",
]
