"""
Simple physics for moving a transform.

Classes:
    MotionComponent: Component that moves a transform by velocity, thrust,
                     impulses, and damping
"""

import math

from beatclicker.engine.component import Component
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.vec2 import Vec2

# Default damping rate, per second. Velocity falls to half in about 0.09
# seconds, which gives movement a slight nudge rather than a glide.
DEFAULT_DAMPING = 8.0

# Default speed below which motion with no thrust comes to rest, in world
# units per second
DEFAULT_REST_SPEED = 0.001


class MotionComponent(Component):
    """
    Component that moves a transform's position with simple physics.

    Motion is independent of any controls. Whatever drives it, a player's
    controller, an AI, or a scripted command, does so by setting thrust or
    applying impulses.

    Each update:

    1. Thrust, an acceleration, is added to the velocity.
    2. Damping reduces the velocity. It is applied as exponential decay, so
       it has the same effect at any frame rate: with no thrust, velocity
       after one second is the same whether that second took one update or
       a hundred.
    3. Velocity is capped at the maximum speed, if there is one.
    4. With no thrust and a speed below the rest speed, motion stops.
    5. The transform moves by the velocity.

    A transform at rest is not touched, so its matrix is not rebuilt.

    Instance Variables
    ==================

    :ivar transform: The transform to move, or None to move nothing
    :vartype transform: TransformComponent or None
    :ivar thrust: Acceleration applied each update until changed, in world
                  units per second squared
    :vartype thrust: Vec2
    :ivar max_speed: Speed cap in world units per second, or None for none
    :vartype max_speed: float or None
    :ivar rest_speed: Speed below which motion with no thrust stops
    :vartype rest_speed: float
    :ivar _velocity: Current velocity in world units per second
    :vartype _velocity: Vec2
    :ivar _damping: Damping rate per second
    :vartype _damping: float
    """

    def __init__(self, transform: TransformComponent | None = None,
                 damping: float = DEFAULT_DAMPING, max_speed: float | None = None,
                 rest_speed: float = DEFAULT_REST_SPEED) -> None:
        """
        Initialize the motion at rest.

        :param transform: The transform to move. Defaults to None.
        :type transform: TransformComponent or None
        :param damping: Damping rate per second. 0 means no damping. Defaults
                        to DEFAULT_DAMPING.
        :type damping: float
        :param max_speed: Speed cap, or None for none. Defaults to None.
        :type max_speed: float or None
        :param rest_speed: Speed below which motion with no thrust stops.
                           Defaults to DEFAULT_REST_SPEED.
        :type rest_speed: float
        :raises ValueError: If damping is negative
        """
        super().__init__()
        self.transform: TransformComponent | None = transform
        self.thrust: Vec2 = Vec2()
        self.max_speed: float | None = max_speed
        self.rest_speed: float = rest_speed
        self._velocity: Vec2 = Vec2()
        self._damping: float = 0.0
        self.damping = damping

    @property
    def damping(self) -> float:
        """
        Get or set the damping rate per second.

        Higher rates stop motion sooner. 0 means no damping.

        :returns: The damping rate
        :rtype: float
        :raises ValueError: On set, if the rate is negative
        """
        return self._damping

    @damping.setter
    def damping(self, damping: float) -> None:
        if damping < 0.0:
            raise ValueError(f"Damping must not be negative, got {damping}")
        self._damping = damping

    @property
    def velocity(self) -> Vec2:
        """
        Get or set the velocity in world units per second.

        :returns: The velocity
        :rtype: Vec2
        """
        return self._velocity

    @velocity.setter
    def velocity(self, velocity: Vec2) -> None:
        self._velocity = velocity

    def apply_impulse(self, impulse: Vec2) -> None:
        """
        Change the velocity at once.

        :param impulse: Change in velocity, in world units per second
        :type impulse: Vec2
        """
        self._velocity = self._velocity + impulse

    def stop(self) -> None:
        """
        Stop all motion: clear the velocity and the thrust.
        """
        self._velocity = Vec2()
        self.thrust = Vec2()

    def update(self, dt: float) -> None:
        """
        Advance the motion by one step.

        :param dt: Time elapsed since the last update, in seconds
        :type dt: float
        """
        if self.transform is None:
            return

        velocity = (self._velocity + self.thrust * dt) * math.exp(-self._damping * dt)

        speed = velocity.get_length()
        if self.max_speed is not None and speed > self.max_speed:
            velocity = velocity * (self.max_speed / speed)
            speed = self.max_speed

        if speed < self.rest_speed and self.thrust == Vec2():
            velocity = Vec2()
        self._velocity = velocity

        if velocity != Vec2():
            self.transform.position = self.transform.position + velocity * dt
