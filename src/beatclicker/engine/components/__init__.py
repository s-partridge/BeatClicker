"""
Reusable components.

Components are composable pieces of functionality owned by entities, systems,
or other components.

Classes:
    Broadcaster: Publishes events to channels
    Listener: Subscribes to channels and auto-unsubscribes on tear_down
    TransformComponent: Position, rotation, and scale in 2D world space
    CameraComponent: TransformComponent that converts between world and screen
    DrawComponent: Base for anything drawn in the world
    HexGridDrawComponent: DrawComponent that fills and outlines hexes
    PolygonDrawComponent: DrawComponent that fills and outlines a polygon
    SpriteDrawComponent: DrawComponent that draws a tinted, outlined sprite
    HexPlacementComponent: Keeps a piece in a place on a hex board
    HitboxComponent: Makes an entity pickable with the pointer
    MotionComponent: Moves a transform by velocity, thrust, impulses, and damping
"""

from beatclicker.engine.components.broadcaster import Broadcaster
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.hex_grid_draw_component import HexGridDrawComponent
from beatclicker.engine.components.hex_placement_component import HexPlacementComponent
from beatclicker.engine.components.hitbox_component import HitboxComponent
from beatclicker.engine.components.listener import Listener
from beatclicker.engine.components.motion_component import MotionComponent
from beatclicker.engine.components.polygon_draw_component import PolygonDrawComponent
from beatclicker.engine.components.sprite_draw_component import SpriteDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent

__all__ = [
    "Broadcaster",
    "CameraComponent",
    "DrawComponent",
    "HexGridDrawComponent",
    "HexPlacementComponent",
    "HitboxComponent",
    "Listener",
    "MotionComponent",
    "PolygonDrawComponent",
    "SpriteDrawComponent",
    "TransformComponent",
]
