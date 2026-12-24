"""
Reusable components.

Components are composable pieces of functionality owned by entities, systems,
or other components.

Classes:
    Broadcaster: Publishes events to channels
    Listener: Subscribes to channels and auto-unsubscribes on tear_down
    TransformComponent: Position, rotation, and scale in 2D world space
    CameraComponent: TransformComponent that converts between world and screen
"""

from beatclicker.engine.components.broadcaster import Broadcaster
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.listener import Listener
from beatclicker.engine.components.transform_component import TransformComponent

__all__ = ["Broadcaster", "CameraComponent", "Listener", "TransformComponent"]
