"""
Controller that pans and zooms a camera.

Classes:
    CameraController: Controller that moves a possessed camera through actions
"""

import math

from beatclicker.engine.camera_entity import CameraEntity
from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.motion_component import MotionComponent
from beatclicker.engine.controller import Controller
from beatclicker.engine.entity import Entity
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.systems.input_system import ActionPhase, InputAction

# Keyboard panning acceleration, in screen pixels per second squared. The
# camera's top keyboard speed is this divided by the motion's damping rate.
DEFAULT_PAN_ACCELERATION = 6400.0

# Zoom velocity added by one wheel step, in natural-log zoom per second. One
# step changes the zoom by a total factor of exp(impulse / damping), about
# 15% with the defaults.
DEFAULT_ZOOM_IMPULSE = 1.4

# Zoom damping rate, per second
DEFAULT_ZOOM_DAMPING = 10.0

# Default zoom limits, in screen pixels per world unit
DEFAULT_MIN_ZOOM = 1.0
DEFAULT_MAX_ZOOM = 200.0

# Zoom velocity below which zooming stops. At this speed, the edge of a large
# window moves by less than a quarter of a pixel each frame. Going on longer
# would only delay the sharp image that is drawn once zooming stops.
DEFAULT_ZOOM_REST_SPEED = 0.02

# Screen direction of each default keyboard pan action. Screen y increases
# downward, so "up" is negative.
_DEFAULT_KEY_PAN_ACTIONS = {
    "pan_left": Vec2(-1.0, 0.0),
    "pan_right": Vec2(1.0, 0.0),
    "pan_up": Vec2(0.0, -1.0),
    "pan_down": Vec2(0.0, 1.0),
}


class CameraController(Controller):
    """
    Controller that pans and zooms a possessed camera.

    Movement goes through a MotionComponent owned by the controller, which
    moves the camera's transform while a camera is possessed:

    - **Keyboard panning**: while a key pan action is held, the motion's
      thrust pushes the camera in that screen direction. On release, the
      camera eases to a stop.
    - **Drag panning**: while the drag action is held, the camera follows the
      pointer exactly, so the point under it stays put. On release, the
      camera keeps the drag's velocity and coasts to a stop.
    - **Wheel zooming**: each step of the zoom action adds to a zoom
      velocity, which then decays. Zooming is centered on the pointer, so the
      world point under it stays fixed. Zoom stays within its limits.

    Panning speeds are in screen pixels, so panning feels the same at any
    zoom level.

    Instance Variables
    ==================

    :ivar drag_action: Action that drags the view
    :vartype drag_action: str
    :ivar zoom_action: Wheel action that zooms
    :vartype zoom_action: str
    :ivar key_pan_actions: Screen direction of each key pan action
    :vartype key_pan_actions: dict[str, Vec2]
    :ivar pan_acceleration: Keyboard panning acceleration, in pixels per
                            second squared
    :vartype pan_acceleration: float
    :ivar zoom_impulse: Zoom velocity added per wheel step
    :vartype zoom_impulse: float
    :ivar zoom_damping: Zoom damping rate, per second
    :vartype zoom_damping: float
    :ivar zoom_rest_speed: Zoom velocity below which zooming stops, in
                           natural-log zoom per second
    :vartype zoom_rest_speed: float
    :ivar min_zoom: Smallest zoom, in pixels per world unit
    :vartype min_zoom: float
    :ivar max_zoom: Largest zoom, in pixels per world unit
    :vartype max_zoom: float
    :ivar _motion: Moves the possessed camera's transform
    :vartype _motion: MotionComponent
    :ivar _camera: The possessed camera, if any
    :vartype _camera: CameraComponent or None
    :ivar _held_pans: Key pan actions currently held
    :vartype _held_pans: set[str]
    :ivar _dragging: Whether the drag action is held
    :vartype _dragging: bool
    :ivar _drag_displacement: Camera movement from dragging since the last
                              update, in world units
    :vartype _drag_displacement: Vec2
    :ivar _drag_velocity: Smoothed camera velocity while dragging
    :vartype _drag_velocity: Vec2
    :ivar _zoom_velocity: Current zoom velocity, in natural-log zoom per second
    :vartype _zoom_velocity: float
    :ivar _zoom_anchor: Screen point the current zoom is centered on
    :vartype _zoom_anchor: Vec2
    """

    def __init__(self, drag_action: str = "pan", zoom_action: str = "zoom",
                 key_pan_actions: dict[str, Vec2] | None = None,
                 pan_acceleration: float = DEFAULT_PAN_ACCELERATION,
                 zoom_impulse: float = DEFAULT_ZOOM_IMPULSE,
                 zoom_damping: float = DEFAULT_ZOOM_DAMPING,
                 zoom_rest_speed: float = DEFAULT_ZOOM_REST_SPEED,
                 min_zoom: float = DEFAULT_MIN_ZOOM, max_zoom: float = DEFAULT_MAX_ZOOM,
                 name: str | None = None) -> None:
        """
        Initialize the controller with no camera.

        :param drag_action: Action that drags the view. Defaults to "pan".
        :type drag_action: str
        :param zoom_action: Wheel action that zooms. Defaults to "zoom".
        :type zoom_action: str
        :param key_pan_actions: Screen direction of each key pan action.
                                Defaults to pan_left, pan_right, pan_up, and
                                pan_down.
        :type key_pan_actions: dict[str, Vec2] or None
        :param pan_acceleration: Keyboard panning acceleration, in pixels per
                                 second squared
        :type pan_acceleration: float
        :param zoom_impulse: Zoom velocity added per wheel step
        :type zoom_impulse: float
        :param zoom_damping: Zoom damping rate, per second
        :type zoom_damping: float
        :param zoom_rest_speed: Zoom velocity below which zooming stops, in
                                natural-log zoom per second
        :type zoom_rest_speed: float
        :param min_zoom: Smallest zoom, in pixels per world unit
        :type min_zoom: float
        :param max_zoom: Largest zoom, in pixels per world unit
        :type max_zoom: float
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :raises ValueError: If the zoom limits are not positive, or the minimum
                            exceeds the maximum
        """
        super().__init__(name=name)
        if min_zoom <= 0.0 or min_zoom > max_zoom:
            raise ValueError(f"Zoom limits must be positive with min <= max, "
                             f"got {min_zoom} and {max_zoom}")
        self.drag_action: str = drag_action
        self.zoom_action: str = zoom_action
        self.key_pan_actions: dict[str, Vec2] = dict(
            _DEFAULT_KEY_PAN_ACTIONS if key_pan_actions is None else key_pan_actions)
        self.pan_acceleration: float = pan_acceleration
        self.zoom_impulse: float = zoom_impulse
        self.zoom_damping: float = zoom_damping
        self.zoom_rest_speed: float = zoom_rest_speed
        self.min_zoom: float = min_zoom
        self.max_zoom: float = max_zoom

        self._motion: MotionComponent = MotionComponent()
        self.add_component(self._motion)
        self._camera: CameraComponent | None = None
        self._held_pans: set[str] = set()
        self._dragging: bool = False
        self._drag_displacement: Vec2 = Vec2()
        self._drag_velocity: Vec2 = Vec2()
        self._zoom_velocity: float = 0.0
        self._zoom_anchor: Vec2 = Vec2()

    @property
    def motion(self) -> MotionComponent:
        """
        Get the motion that moves the possessed camera.

        :returns: The controller's motion component
        :rtype: MotionComponent
        """
        return self._motion

    def possess(self, target: Entity) -> None:
        """
        Take control of a camera, releasing any current target first.

        :param target: The camera to control
        :type target: CameraEntity
        :raises TypeError: If the target is not a CameraEntity
        """
        if not isinstance(target, CameraEntity):
            raise TypeError(f"CameraController can only possess a CameraEntity, got {target!r}")
        super().possess(target)

    def _on_possess(self, target: Entity) -> None:
        """
        Start moving the camera's transform.

        :param target: The new camera
        :type target: Entity
        """
        super()._on_possess(target)
        self._camera = target.camera_component
        self._motion.transform = self._camera

    def _on_release(self, target: Entity) -> None:
        """
        Stop all movement and let go of the camera's transform.

        :param target: The former camera
        :type target: Entity
        """
        self._motion.stop()
        self._motion.transform = None
        self._camera = None
        self._held_pans.clear()
        self._dragging = False
        self._drag_displacement = Vec2()
        self._drag_velocity = Vec2()
        self._zoom_velocity = 0.0
        super()._on_release(target)

    def _on_action(self, action: InputAction) -> None:
        """
        Respond to pan and zoom actions.

        :param action: The action event
        :type action: InputAction
        """
        super()._on_action(action)
        if self._camera is None:
            return

        if action.name == self.drag_action:
            self._on_drag(action)
        elif action.name in self.key_pan_actions:
            if action.phase is ActionPhase.PRESSED:
                self._held_pans.add(action.name)
            elif action.phase is ActionPhase.RELEASED:
                self._held_pans.discard(action.name)
        elif action.name == self.zoom_action and action.phase is ActionPhase.TRIGGERED:
            self._zoom_velocity += self.zoom_impulse * action.delta.y
            self._zoom_anchor = action.position

    def _on_update(self, dt: float) -> None:
        """
        Update the drag velocity, keyboard thrust, and zoom.

        :param dt: Time elapsed since the last update, in seconds
        :type dt: float
        """
        super()._on_update(dt)
        if self._camera is None or dt <= 0.0:
            return

        if self._dragging:
            # Average with the previous estimate to smooth out uneven pointer
            # events. A frame with no movement pulls the estimate toward zero,
            # so holding still before releasing does not fling the view.
            frame_velocity = self._drag_displacement / dt
            self._drag_velocity = (self._drag_velocity + frame_velocity) * 0.5
            self._drag_displacement = Vec2()

        direction = Vec2()
        for name in self._held_pans:
            direction = direction + self.key_pan_actions[name]
        if direction == Vec2():
            self._motion.thrust = Vec2()
        else:
            screen_thrust = direction.normalize() * self.pan_acceleration
            self._motion.thrust = self._camera.screen_to_world.transform_vector(screen_thrust)

        self._update_zoom(dt)

    def _on_drag(self, action: InputAction) -> None:
        """
        Respond to the drag action.

        :param action: A drag action event
        :type action: InputAction
        """
        if action.phase is ActionPhase.PRESSED:
            self._dragging = True
            self._motion.stop()
            self._drag_displacement = Vec2()
            self._drag_velocity = Vec2()
        elif action.phase is ActionPhase.MOVED and self._dragging:
            # Moving the camera opposite to the pointer keeps the world point
            # under the pointer fixed
            movement = self._camera.screen_to_world.transform_vector(action.delta)
            self._camera.position = self._camera.position - movement
            self._drag_displacement = self._drag_displacement - movement
        elif action.phase is ActionPhase.RELEASED and self._dragging:
            self._dragging = False
            self._motion.velocity = self._drag_velocity

    def _update_zoom(self, dt: float) -> None:
        """
        Advance the zoom by one step, centered on the zoom anchor.

        :param dt: Time elapsed since the last update, in seconds
        :type dt: float
        """
        if self._zoom_velocity == 0.0:
            return

        camera = self._camera
        anchor_before = camera.screen_to_world.transform_point(self._zoom_anchor)
        zoom = camera.zoom * math.exp(self._zoom_velocity * dt)
        clamped = min(max(zoom, self.min_zoom), self.max_zoom)
        camera.zoom = clamped

        # Move the camera so the world point under the anchor stays there
        anchor_after = camera.screen_to_world.transform_point(self._zoom_anchor)
        camera.position = camera.position + (anchor_before - anchor_after)

        self._zoom_velocity *= math.exp(-self.zoom_damping * dt)
        if clamped != zoom or abs(self._zoom_velocity) < self.zoom_rest_speed:
            self._zoom_velocity = 0.0
