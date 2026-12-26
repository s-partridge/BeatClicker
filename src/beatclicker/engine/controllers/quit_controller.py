"""
Controller that shuts the engine down on an action.

Classes:
    QuitController: Controller that stops the engine when its action is pressed
"""

from beatclicker.engine.controller import Controller
from beatclicker.engine.systems.input_system import ActionPhase, InputAction


class QuitController(Controller):
    """
    Controller that stops the engine's main loop when its action is pressed.

    Possesses nothing. Bind a key to its action in the InputSystem, such as
    ESC to "quit".

    Instance Variables
    ==================

    :ivar action: Name of the action that quits
    :vartype action: str
    """

    def __init__(self, action: str = "quit", name: str | None = None) -> None:
        """
        Initialize the controller.

        :param action: Name of the action that quits. Defaults to "quit".
        :type action: str
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        super().__init__(name=name)
        self.action: str = action

    def _on_action(self, action: InputAction) -> None:
        """
        Stop the engine when the quit action is pressed.

        :param action: The action event
        :type action: InputAction
        """
        if action.name == self.action and action.phase is ActionPhase.PRESSED:
            from beatclicker.engine import engine
            engine.shutdown()
