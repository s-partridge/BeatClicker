"""
Controller that shows and hides UI on an action.

Classes:
    VisibilityController: Controller that toggles a possessed WidgetContext
"""

from beatclicker.engine.controller import Controller
from beatclicker.engine.entity import Entity
from beatclicker.engine.systems.input_system import ActionPhase, InputAction
from beatclicker.engine.widgets.widget_context import WidgetContext


class VisibilityController(Controller):
    """
    Controller that shows or hides a WidgetContext when its action is pressed.

    Possesses the WidgetContext to toggle. Bind a key to its action in the
    InputSystem, such as F3 to "toggle_frame_stats".

    Instance Variables
    ==================

    :ivar action: Name of the action that toggles the target
    :vartype action: str
    """

    def __init__(self, action: str, name: str | None = None) -> None:
        """
        Initialize the controller with no target.

        :param action: Name of the action that toggles the target
        :type action: str
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        super().__init__(name=name)
        self.action: str = action

    def possess(self, target: Entity) -> None:
        """
        Take control of a WidgetContext, releasing any current target first.

        :param target: The WidgetContext to toggle
        :type target: WidgetContext
        :raises TypeError: If the target is not a WidgetContext
        """
        if not isinstance(target, WidgetContext):
            raise TypeError(
                f"VisibilityController can only possess a WidgetContext, got {target!r}")
        super().possess(target)

    def _on_action(self, action: InputAction) -> None:
        """
        Toggle the target when the action is pressed.

        :param action: The action event
        :type action: InputAction
        """
        super()._on_action(action)
        if self.target is None:
            return
        if action.name == self.action and action.phase is ActionPhase.PRESSED:
            self.target.visible = not self.target.visible
