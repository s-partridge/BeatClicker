"""Tests for axial hex coordinates, neighbors, rotation, and area queries."""

import pytest

from beatclicker.engine.hex import (
    HEX_DIRECTIONS,
    HexCoord,
    get_hexes_in_radius,
    get_ring,
)

ORIGIN = HexCoord(0, 0)

# Off-origin center used to confirm operations do not assume the origin
CENTER = HexCoord(3, -7)


def get_hexes_by_brute_force(center: HexCoord, radius: int) -> set[HexCoord]:
    """Collect every hex within radius by scanning a bounding box."""
    found = set()
    for q in range(center.q - radius, center.q + radius + 1):
        for r in range(center.r - radius, center.r + radius + 1):
            candidate = HexCoord(q, r)
            if candidate.distance_to(center) <= radius:
                found.add(candidate)
    return found


# --- Value behavior ---

def test_cube_components_sum_to_zero() -> None:
    coord = HexCoord(4, -9)
    assert coord.q + coord.r + coord.s == 0


def test_addition_and_subtraction() -> None:
    assert HexCoord(1, 2) + HexCoord(3, -5) == HexCoord(4, -3)
    assert HexCoord(1, 2) - HexCoord(3, -5) == HexCoord(-2, 7)


def test_multiplication_by_integer_from_either_side() -> None:
    assert HexCoord(2, -1) * 3 == HexCoord(6, -3)
    assert 3 * HexCoord(2, -1) == HexCoord(6, -3)


def test_coordinates_are_hashable_and_compare_by_value() -> None:
    assert {HexCoord(1, 1), HexCoord(1, 1), HexCoord(2, 0)} == {HexCoord(1, 1), HexCoord(2, 0)}


def test_coordinates_are_immutable() -> None:
    coord = HexCoord(1, 1)
    with pytest.raises(AttributeError):
        coord.q = 5


# --- Distance ---

def test_distance_to_self_is_zero() -> None:
    assert CENTER.distance_to(CENTER) == 0


@pytest.mark.parametrize("a, b, expected", [
    (HexCoord(0, 0), HexCoord(3, -1), 3),
    (HexCoord(-2, 3), HexCoord(1, -1), 4),
    (HexCoord(0, 0), HexCoord(0, -5), 5),
    (HexCoord(2, 2), HexCoord(-2, -2), 8),
])
def test_distance_known_values(a: HexCoord, b: HexCoord, expected: int) -> None:
    assert a.distance_to(b) == expected
    assert b.distance_to(a) == expected


# --- Neighbors ---

def test_directions_are_six_unique_unit_steps() -> None:
    assert len(set(HEX_DIRECTIONS)) == 6
    for direction in HEX_DIRECTIONS:
        assert direction.distance_to(ORIGIN) == 1


def test_neighbors_follow_direction_order() -> None:
    expected = [CENTER + direction for direction in HEX_DIRECTIONS]
    assert CENTER.get_neighbors() == expected


def test_neighbors_are_all_at_distance_one() -> None:
    for neighbor in CENTER.get_neighbors():
        assert neighbor.distance_to(CENTER) == 1


@pytest.mark.parametrize("direction, wrapped", [(6, 0), (7, 1), (-1, 5), (-6, 0)])
def test_neighbor_direction_wraps(direction: int, wrapped: int) -> None:
    assert CENTER.get_neighbor(direction) == CENTER.get_neighbor(wrapped)


def test_opposite_directions_cancel() -> None:
    for index in range(3):
        assert HEX_DIRECTIONS[index] + HEX_DIRECTIONS[index + 3] == ORIGIN


# --- Rotation ---

def test_rotating_a_direction_one_step_gives_the_next_direction() -> None:
    """Directions are ordered clockwise, matching positive rotation."""
    for index, direction in enumerate(HEX_DIRECTIONS):
        assert direction.rotate(1) == HEX_DIRECTIONS[(index + 1) % 6]


def test_six_steps_is_identity() -> None:
    assert HexCoord(4, -1).rotate(6) == HexCoord(4, -1)


def test_negative_steps_undo_positive_steps() -> None:
    coord = HexCoord(4, -1)
    for steps in range(1, 6):
        assert coord.rotate(steps).rotate(-steps) == coord


def test_rotation_about_center_preserves_distance() -> None:
    coord = CENTER + HexCoord(2, 1)
    for steps in range(6):
        assert coord.rotate(steps, CENTER).distance_to(CENTER) == coord.distance_to(CENTER)


def test_rotating_center_about_itself_is_unchanged() -> None:
    assert CENTER.rotate(2, CENTER) == CENTER


def test_three_steps_reflects_through_center() -> None:
    offset = HexCoord(2, -3)
    assert (CENTER + offset).rotate(3, CENTER) == CENTER - offset


# --- Rounding ---

def test_from_fractional_with_integer_input() -> None:
    assert HexCoord.from_fractional(3.0, -2.0) == HexCoord(3, -2)


@pytest.mark.parametrize("dq, dr", [(0.2, -0.1), (-0.25, 0.1), (0.1, 0.15), (-0.1, -0.2)])
def test_from_fractional_near_center_rounds_to_that_hex(dq: float, dr: float) -> None:
    assert HexCoord.from_fractional(CENTER.q + dq, CENTER.r + dr) == CENTER


def test_from_fractional_repairs_cube_constraint() -> None:
    """
    (0.7, 0.55) rounds component-wise to (1, 1, -1), which is not a valid
    hex. The nearest hex is (1, 0).
    """
    assert HexCoord.from_fractional(0.7, 0.55) == HexCoord(1, 0)


# --- Radius queries ---

def test_radius_zero_is_only_the_center() -> None:
    assert get_hexes_in_radius(CENTER, 0) == [CENTER]


@pytest.mark.parametrize("radius", [1, 2, 3, 4])
def test_radius_count(radius: int) -> None:
    assert len(get_hexes_in_radius(CENTER, radius)) == 3 * radius * (radius + 1) + 1


@pytest.mark.parametrize("radius", [1, 2, 5])
def test_radius_matches_brute_force(radius: int) -> None:
    hexes = get_hexes_in_radius(CENTER, radius)
    assert len(hexes) == len(set(hexes))
    assert set(hexes) == get_hexes_by_brute_force(CENTER, radius)


def test_negative_radius_raises() -> None:
    with pytest.raises(ValueError):
        get_hexes_in_radius(CENTER, -1)


# --- Rings ---

def test_ring_zero_is_only_the_center() -> None:
    assert get_ring(CENTER, 0) == [CENTER]


@pytest.mark.parametrize("radius", [1, 2, 3])
def test_ring_count_and_distance(radius: int) -> None:
    ring = get_ring(CENTER, radius)
    assert len(ring) == 6 * radius
    assert len(set(ring)) == 6 * radius
    for coord in ring:
        assert coord.distance_to(CENTER) == radius


@pytest.mark.parametrize("radius", [1, 2, 3])
def test_ring_is_a_closed_path(radius: int) -> None:
    ring = get_ring(CENTER, radius)
    for index, coord in enumerate(ring):
        assert coord.distance_to(ring[(index + 1) % len(ring)]) == 1


@pytest.mark.parametrize("radius", [1, 2, 3])
def test_ring_is_clockwise(radius: int) -> None:
    """One clockwise rotation step advances each ring position by radius."""
    ring = get_ring(CENTER, radius)
    for index, coord in enumerate(ring):
        assert coord.rotate(1, CENTER) == ring[(index + radius) % len(ring)]


def test_rings_partition_the_radius() -> None:
    combined = []
    for radius in range(4):
        combined.extend(get_ring(CENTER, radius))
    assert len(combined) == len(set(combined))
    assert set(combined) == set(get_hexes_in_radius(CENTER, 3))


def test_negative_ring_radius_raises() -> None:
    with pytest.raises(ValueError):
        get_ring(CENTER, -1)
