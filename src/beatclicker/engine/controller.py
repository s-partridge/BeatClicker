"""
Base class for entities that act on input actions.

Classes:
    Controller: Entity that receives input actions and acts on a target
"""

from __future__ import annotations

from beatclicker.engine.components.listener import Listener
from beatclicker.engine.entity import Entity
from beatclicker.engine.systems.input_system import INPUT_ACTION_CHANNEL, InputAction


class Controller(Entity):
    """
    Entity that receives input actions and acts on a target it possesses.

    A controller and its target are separate objects. The controller holds a
    reference to the target and does not own it: possessing a target links
    them, and releasing it unlinks them, without affecting the target's
    lifecycle. A controller may possess nothing, if it acts on no entity.

    Once set up, the controller receives every InputAction published by the
    InputSystem. While disabled, it ignores them. Subclasses override
    _on_action() to respond, and _on_possess() and _on_release() to react to
    a change of target.

    Instance Variables
    ==================

    :ivar enabled: When False, input actions are ignored
    :vartype enabled: bool
    :ivar _target: The possessed entity, if any
    :vartype _target: Entity or None
    """

    def __init__(self, name: str | None = None, enabled: bool = True) -> None:
        """
        Initialize the controller with no target.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :param enabled: Whether the controller responds to input actions.
                        Defaults to True.
        :type enabled: bool
        """
        super().__init__(name=name)
        self.enabled: bool = enabled
        self._target: Entity | None = None

    @property
    def target(self) -> Entity | None:
        """
        Get the possessed entity.

        :returns: The target, or None if nothing is possessed
        :rtype: Entity or None
        """
        return self._target

    def possess(self, target: Entity) -> None:
        """
        Take control of an entity, releasing any current target first.

        :param target: The entity to control. The controller does not own it.
        :type target: Entity
        """
        if self._target is not None:
            self.release()
        self._target = target
        self._on_possess(target)

    def release(self) -> None:
        """
        Give up control of the current target, if any.
        """
        if self._target is None:
            return
        target = self._target
        self._target = None
        self._on_release(target)

    def _on_set_up(self) -> None:
        """
        Subscribe to input actions.
        """
        super()._on_set_up()
        from beatclicker.engine import engine
        listener = Listener(engine.event_dispatcher)
        self.add_component(listener)
        listener.subscribe(INPUT_ACTION_CHANNEL, self._receive_action)

    def _receive_action(self, action: InputAction) -> None:
        """
        Pass an input action to _on_action() if the controller is enabled.

        :param action: The action event
        :type action: InputAction
        """
        if self.enabled:
            self._on_action(action)

    def _on_action(self, action: InputAction) -> None:
        """
        Respond to an input action. Called only while enabled.

        Override to respond to actions. Every action is delivered; check its
        name for the ones this controller handles.

        :param action: The action event
        :type action: InputAction
        """
        pass

    def _on_possess(self, target: Entity) -> None:
        """
        React to taking control of a target.

        :param target: The new target
        :type target: Entity
        """
        pass

    def _on_release(self, target: Entity) -> None:
        """
        React to giving up control of a target.

        :param target: The former target
        :type target: Entity
        """
        pass
