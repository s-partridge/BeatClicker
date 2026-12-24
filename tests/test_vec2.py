"""Tests for the Vec2 value type."""

import math

import pytest

from beatclicker.engine.math import Vec2


def test_default_is_origin() -> None:
    assert Vec2() == Vec2(0.0, 0.0)


def test_arithmetic() -> None:
    assert Vec2(1.0, 2.0) + Vec2(3.0, -5.0) == Vec2(4.0, -3.0)
    assert Vec2(1.0, 2.0) - Vec2(3.0, -5.0) == Vec2(-2.0, 7.0)
    assert -Vec2(1.0, -2.0) == Vec2(-1.0, 2.0)


def test_scalar_multiplication_and_division() -> None:
    assert Vec2(1.5, -2.0) * 2.0 == Vec2(3.0, -4.0)
    assert 2.0 * Vec2(1.5, -2.0) == Vec2(3.0, -4.0)
    assert Vec2(3.0, -4.0) / 2.0 == Vec2(1.5, -2.0)


def test_vectors_are_immutable_and_hashable() -> None:
    vector = Vec2(1.0, 2.0)
    with pytest.raises(AttributeError):
        vector.x = 5.0
    assert {Vec2(1.0, 2.0), Vec2(1.0, 2.0)} == {Vec2(1.0, 2.0)}


def test_dot_product() -> None:
    assert Vec2(1.0, 2.0).dot(Vec2(3.0, 4.0)) == 11.0
    assert Vec2(1.0, 0.0).dot(Vec2(0.0, 1.0)) == 0.0


def test_cross_product_sign() -> None:
    """+y is counterclockwise from +x when y increases upward."""
    assert Vec2(1.0, 0.0).cross(Vec2(0.0, 1.0)) == 1.0
    assert Vec2(0.0, 1.0).cross(Vec2(1.0, 0.0)) == -1.0
    assert Vec2(2.0, 1.0).cross(Vec2(4.0, 2.0)) == 0.0


def test_length() -> None:
    assert Vec2(3.0, 4.0).get_length() == 5.0
    assert Vec2(3.0, 4.0).get_length_squared() == 25.0


def test_distance() -> None:
    assert Vec2(1.0, 1.0).distance_to(Vec2(4.0, 5.0)) == 5.0


def test_normalize_keeps_direction_with_unit_length() -> None:
    unit = Vec2(3.0, -4.0).normalize()
    assert unit.get_length() == pytest.approx(1.0)
    assert unit.to_tuple() == pytest.approx((0.6, -0.8))


def test_normalize_zero_raises() -> None:
    with pytest.raises(ValueError):
        Vec2().normalize()


def test_to_tuple() -> None:
    assert Vec2(1.5, -2.5).to_tuple() == (1.5, -2.5)


def test_length_of_diagonal_unit_square() -> None:
    assert Vec2(1.0, 1.0).get_length() == pytest.approx(math.sqrt(2.0))
