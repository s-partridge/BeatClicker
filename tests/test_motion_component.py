"""Tests for MotionComponent."""

import math

import pytest

from beatclicker.engine.components.motion_component import MotionComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Vec2


def assert_vectors_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two vectors are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


class CountingTransform(TransformComponent):
    """Transform that counts how often its matrix is rebuilt."""

    def __init__(self) -> None:
        super().__init__()
        self.rebuild_count = 0

    def _rebuild_transform(self) -> None:
        super()._rebuild_transform()
        self.rebuild_count += 1


def test_without_transform_update_does_nothing() -> None:
    motion = MotionComponent()
    motion.apply_impulse(Vec2(1.0, 0.0))
    motion.update(0.1)
    assert motion.velocity == Vec2(1.0, 0.0)


def test_impulse_moves_and_decays() -> None:
    """After one step, velocity is the impulse decayed by exp(-damping * dt)."""
    transform = TransformComponent()
    motion = MotionComponent(transform, damping=2.0)
    motion.apply_impulse(Vec2(4.0, 0.0))
    motion.update(0.5)
    expected_velocity = 4.0 * math.exp(-1.0)
    assert_vectors_close(motion.velocity, Vec2(expected_velocity, 0.0))
    assert_vectors_close(transform.position, Vec2(expected_velocity * 0.5, 0.0))


def test_thrust_accelerates_from_rest() -> None:
    transform = TransformComponent()
    motion = MotionComponent(transform, damping=0.0)
    motion.thrust = Vec2(0.0, 2.0)
    motion.update(0.5)
    assert_vectors_close(motion.velocity, Vec2(0.0, 1.0))
    assert_vectors_close(transform.position, Vec2(0.0, 0.5))


def test_no_damping_keeps_constant_velocity() -> None:
    transform = TransformComponent()
    motion = MotionComponent(transform, damping=0.0)
    motion.apply_impulse(Vec2(3.0, 0.0))
    for _ in range(4):
        motion.update(0.25)
    assert_vectors_close(motion.velocity, Vec2(3.0, 0.0))
    assert_vectors_close(transform.position, Vec2(3.0, 0.0))


def test_damping_is_independent_of_frame_rate() -> None:
    """With no thrust, velocity after one second is the same at any step size."""
    coarse = MotionComponent(TransformComponent(), damping=3.0, rest_speed=0.0)
    fine = MotionComponent(TransformComponent(), damping=3.0, rest_speed=0.0)
    coarse.apply_impulse(Vec2(10.0, 0.0))
    fine.apply_impulse(Vec2(10.0, 0.0))
    for _ in range(10):
        coarse.update(0.1)
    for _ in range(100):
        fine.update(0.01)
    assert_vectors_close(coarse.velocity, fine.velocity)
    assert_vectors_close(coarse.velocity, Vec2(10.0 * math.exp(-3.0), 0.0))


def test_speed_is_capped() -> None:
    motion = MotionComponent(TransformComponent(), damping=0.0, max_speed=5.0)
    motion.apply_impulse(Vec2(30.0, 40.0))
    motion.update(0.1)
    assert motion.velocity.get_length() == pytest.approx(5.0)
    assert_vectors_close(motion.velocity.normalize(), Vec2(0.6, 0.8))


def test_slow_motion_comes_to_rest() -> None:
    transform = TransformComponent()
    motion = MotionComponent(transform, damping=8.0)
    motion.apply_impulse(Vec2(1.0, 0.0))
    for _ in range(200):
        motion.update(1.0 / 60.0)
    assert motion.velocity == Vec2()


def test_thrust_prevents_rest() -> None:
    """Even a tiny thrust keeps motion going instead of snapping to rest."""
    motion = MotionComponent(TransformComponent(), damping=8.0, rest_speed=1.0)
    motion.thrust = Vec2(0.001, 0.0)
    motion.update(0.1)
    assert motion.velocity != Vec2()


def test_transform_at_rest_is_not_rebuilt() -> None:
    transform = CountingTransform()
    motion = MotionComponent(transform)
    transform.local_to_world
    for _ in range(10):
        motion.update(0.1)
    transform.local_to_world
    assert transform.rebuild_count == 1


def test_stop_clears_velocity_and_thrust() -> None:
    motion = MotionComponent(TransformComponent())
    motion.apply_impulse(Vec2(1.0, 1.0))
    motion.thrust = Vec2(2.0, 0.0)
    motion.stop()
    assert motion.velocity == Vec2()
    assert motion.thrust == Vec2()


def test_negative_damping_is_rejected() -> None:
    with pytest.raises(ValueError):
        MotionComponent(damping=-1.0)
    motion = MotionComponent()
    with pytest.raises(ValueError):
        motion.damping = -0.5
