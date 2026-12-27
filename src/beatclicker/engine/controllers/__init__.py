"""
Concrete controllers.

Classes:
    CameraController: Controller that pans and zooms a possessed camera
    QuitController: Controller that stops the engine when its action is pressed
    VisibilityController: Controller that toggles a possessed WidgetContext
"""

from beatclicker.engine.controllers.camera_controller import CameraController
from beatclicker.engine.controllers.quit_controller import QuitController
from beatclicker.engine.controllers.visibility_controller import VisibilityController

__all__ = ["CameraController", "QuitController", "VisibilityController"]
