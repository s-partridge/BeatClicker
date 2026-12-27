"""Tests for the Affine2D transform value type."""

import math

import pytest

from beatclicker.engine.math import Affine2D, Vec2

QUARTER_TURN = math.pi / 2.0

# A transform with non-uniform scale, rotation, and translation, used where a
# general transform is needed
GENERAL = Affine2D.compose(Vec2(10.0, -4.0), 0.7, Vec2(2.0, 0.5))

SAMPLE_POINTS = [Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(0.0, 1.0), Vec2(-3.5, 2.25)]


def assert_transforms_close(actual: Affine2D, expected: Affine2D) -> None:
    """Assert that two transforms have approximately equal components."""
    assert (actual.a, actual.b, actual.c, actual.d, actual.tx, actual.ty) == pytest.approx(
        (expected.a, expected.b, expected.c, expected.d, expected.tx, expected.ty))


def assert_points_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two points are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


# --- Basic transforms ---

def test_identity_leaves_points_unchanged() -> None:
    for point in SAMPLE_POINTS:
        assert Affine2D.identity().transform_point(point) == point


def test_translation_moves_points() -> None:
    translation = Affine2D.from_translation(Vec2(5.0, -2.0))
    assert translation.transform_point(Vec2(1.0, 1.0)) == Vec2(6.0, -1.0)


def test_translation_does_not_affect_vectors() -> None:
    translation = Affine2D.from_translation(Vec2(5.0, -2.0))
    assert translation.transform_vector(Vec2(1.0, 1.0)) == Vec2(1.0, 1.0)


def test_positive_rotation_turns_x_toward_y() -> None:
    """In the engine's y-up world, this is counterclockwise."""
    rotation = Affine2D.from_rotation(QUARTER_TURN)
    assert_points_close(rotation.transform_point(Vec2(1.0, 0.0)), Vec2(0.0, 1.0))
    assert_points_close(rotation.transform_point(Vec2(0.0, 1.0)), Vec2(-1.0, 0.0))


def test_rotation_preserves_length() -> None:
    rotation = Affine2D.from_rotation(1.1)
    point = Vec2(3.0, 4.0)
    assert rotation.transform_point(point).get_length() == pytest.approx(5.0)


def test_scale_scales_each_axis() -> None:
    scale = Affine2D.from_scale(Vec2(2.0, 3.0))
    assert scale.transform_point(Vec2(1.0, 1.0)) == Vec2(2.0, 3.0)


# --- Batches and bounds ---

def test_transform_points_matches_transform_point() -> None:
    points = [point.to_tuple() for point in SAMPLE_POINTS]
    expected = [GENERAL.transform_point(point).to_tuple() for point in SAMPLE_POINTS]
    assert GENERAL.transform_points(points) == expected


def test_transform_points_of_nothing_is_empty() -> None:
    assert GENERAL.transform_points([]) == []


def test_transform_points_to_pixels_rounds_down() -> None:
    """Rounds toward negative infinity on both sides of zero."""
    points = Affine2D(tx=0.5).transform_points_to_pixels([(1.0, 2.9), (-1.0, -2.9)])
    assert points == [(1.0, 2.0), (-1.0, -3.0)]


def test_snap_translation_rounds_only_the_translation() -> None:
    snapped = Affine2D(a=1.5, b=0.2, c=0.3, d=2.5, tx=3.7, ty=-1.2).snap_translation()
    assert snapped == Affine2D(a=1.5, b=0.2, c=0.3, d=2.5, tx=4.0, ty=-1.0)


def test_transform_bounds_orders_mirrored_corners() -> None:
    """Negating y, as the camera does, swaps which corner has the smallest y."""
    transform = Affine2D(a=2.0, d=-1.0, tx=10.0)
    minimum, maximum = transform.transform_bounds(Vec2(1.0, 2.0), Vec2(3.0, 5.0))
    assert_points_close(minimum, Vec2(12.0, -5.0))
    assert_points_close(maximum, Vec2(16.0, -2.0))


def test_transform_bounds_contains_a_rotated_rectangle() -> None:
    """A 2 x 2 square turned an eighth of a turn is 2 * sqrt(2) across."""
    rotation = Affine2D.from_rotation(math.pi / 4.0)
    minimum, maximum = rotation.transform_bounds(Vec2(-1.0, -1.0), Vec2(1.0, 1.0))
    assert_points_close(minimum, Vec2(-math.sqrt(2.0), -math.sqrt(2.0)))
    assert_points_close(maximum, Vec2(math.sqrt(2.0), math.sqrt(2.0)))


# --- Composition ---

def test_compose_scales_then_rotates_then_translates() -> None:
    transform = Affine2D.compose(Vec2(10.0, 0.0), QUARTER_TURN, Vec2(2.0, 1.0))
    # (1, 0) scales to (2, 0), rotates to (0, 2), translates to (10, 2)
    assert_points_close(transform.transform_point(Vec2(1.0, 0.0)), Vec2(10.0, 2.0))


def test_compose_matches_product_of_parts() -> None:
    translation = Vec2(10.0, -4.0)
    rotation = 0.7
    scale = Vec2(2.0, 0.5)
    expected = (Affine2D.from_translation(translation)
                @ Affine2D.from_rotation(rotation)
                @ Affine2D.from_scale(scale))
    assert_transforms_close(Affine2D.compose(translation, rotation, scale), expected)


def test_matmul_applies_right_operand_first() -> None:
    translate = Affine2D.from_translation(Vec2(1.0, 0.0))
    rotate = Affine2D.from_rotation(QUARTER_TURN)
    point = Vec2(1.0, 0.0)
    # Rotate first: (1, 0) -> (0, 1), then translate -> (1, 1)
    assert_points_close((translate @ rotate).transform_point(point), Vec2(1.0, 1.0))
    # Translate first: (1, 0) -> (2, 0), then rotate -> (0, 2)
    assert_points_close((rotate @ translate).transform_point(point), Vec2(0.0, 2.0))


def test_matmul_matches_sequential_application() -> None:
    first = Affine2D.compose(Vec2(1.0, 2.0), 0.3, Vec2(1.5, 1.5))
    second = Affine2D.compose(Vec2(-4.0, 0.5), -1.2, Vec2(0.5, 2.0))
    for point in SAMPLE_POINTS:
        assert_points_close((second @ first).transform_point(point),
                            second.transform_point(first.transform_point(point)))


def test_matmul_is_associative() -> None:
    first = Affine2D.from_translation(Vec2(3.0, 1.0))
    second = Affine2D.from_rotation(0.4)
    third = Affine2D.from_scale(Vec2(2.0, -1.0))
    assert_transforms_close((first @ second) @ third, first @ (second @ third))


def test_identity_is_neutral_for_matmul() -> None:
    assert_transforms_close(Affine2D.identity() @ GENERAL, GENERAL)
    assert_transforms_close(GENERAL @ Affine2D.identity(), GENERAL)


# --- Determinant and inverse ---

def test_determinant_is_area_scale() -> None:
    assert GENERAL.get_determinant() == pytest.approx(2.0 * 0.5)


def test_mirroring_has_negative_determinant() -> None:
    assert Affine2D.from_scale(Vec2(-1.0, 1.0)).get_determinant() == -1.0


def test_inverse_undoes_transform() -> None:
    inverse = GENERAL.inverse()
    for point in SAMPLE_POINTS:
        assert_points_close(inverse.transform_point(GENERAL.transform_point(point)), point)
        assert_points_close(GENERAL.transform_point(inverse.transform_point(point)), point)


def test_inverse_product_is_identity() -> None:
    assert_transforms_close(GENERAL @ GENERAL.inverse(), Affine2D.identity())
    assert_transforms_close(GENERAL.inverse() @ GENERAL, Affine2D.identity())


def test_zero_scale_cannot_be_inverted() -> None:
    with pytest.raises(ValueError):
        Affine2D.from_scale(Vec2(0.0, 1.0)).inverse()
