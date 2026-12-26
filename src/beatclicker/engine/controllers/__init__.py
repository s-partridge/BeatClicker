"""
Concrete controllers.

Classes:
    CameraController: Controller that pans and zooms a possessed camera
    QuitController: Controller that stops the engine when its action is pressed
"""

from beatclicker.engine.controllers.camera_controller import CameraController
from beatclicker.engine.controllers.quit_controller import QuitController

__all__ = ["CameraController", "QuitController"]
