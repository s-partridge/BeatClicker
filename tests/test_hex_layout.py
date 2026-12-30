"""Tests for mapping between hex coordinates and 2D layout points."""

import math

import pytest

from beatclicker.engine.hex import (
    HexCoord,
    HexLayout,
    HexOrientation,
    OffsetConvention,
    get_hexes_in_radius,
)
from beatclicker.engine.math import Vec2

SQRT3 = math.sqrt(3.0)

POINTY_UNIT = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))
FLAT_UNIT = HexLayout(HexOrientation.FLAT, Vec2(1.0, 1.0))

# Layouts with non-uniform size and a non-zero origin
POINTY_STRETCHED = HexLayout(HexOrientation.POINTY, Vec2(16.0, 18.0), Vec2(100.0, 50.0))
FLAT_STRETCHED = HexLayout(HexOrientation.FLAT, Vec2(20.0, 12.0), Vec2(-40.0, 7.5))
ALL_LAYOUTS = [POINTY_UNIT, FLAT_UNIT, POINTY_STRETCHED, FLAT_STRETCHED]


def get_signed_area(points: list[Vec2]) -> float:
    """Compute twice the signed area of a polygon (shoelace formula)."""
    total = 0.0
    for index, point in enumerate(points):
        total += point.cross(points[(index + 1) % len(points)])
    return total


def assert_points_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two points are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


def points_are_close(first: Vec2, second: Vec2) -> bool:
    """Check whether two points are approximately equal."""
    return first.to_tuple() == pytest.approx(second.to_tuple())


# --- Centers ---

@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_origin_hex_is_at_layout_origin(layout: HexLayout) -> None:
    assert_points_close(layout.hex_to_point(HexCoord(0, 0)), layout.origin)


@pytest.mark.parametrize("coord, expected", [
    (HexCoord(1, 0), Vec2(SQRT3, 0.0)),
    (HexCoord(0, 1), Vec2(SQRT3 / 2.0, -1.5)),
    (HexCoord(-1, 1), Vec2(-SQRT3 / 2.0, -1.5)),
])
def test_pointy_centers(coord: HexCoord, expected: Vec2) -> None:
    assert_points_close(POINTY_UNIT.hex_to_point(coord), expected)


@pytest.mark.parametrize("coord, expected", [
    (HexCoord(1, 0), Vec2(1.5, -SQRT3 / 2.0)),
    (HexCoord(0, 1), Vec2(0.0, -SQRT3)),
    (HexCoord(1, -1), Vec2(1.5, SQRT3 / 2.0)),
])
def test_flat_centers(coord: HexCoord, expected: Vec2) -> None:
    assert_points_close(FLAT_UNIT.hex_to_point(coord), expected)


@pytest.mark.parametrize("layout", [POINTY_UNIT, FLAT_UNIT])
def test_regular_neighbor_spacing(layout: HexLayout) -> None:
    center = HexCoord(2, -1)
    center_point = layout.hex_to_point(center)
    for neighbor in center.get_neighbors():
        assert layout.hex_to_point(neighbor).distance_to(center_point) == pytest.approx(SQRT3)


def test_size_scales_each_axis_independently() -> None:
    layout = HexLayout(HexOrientation.POINTY, Vec2(2.0, 3.0))
    assert_points_close(layout.hex_to_point(HexCoord(0, 1)), Vec2(SQRT3, -4.5))


# --- Point to hex ---

@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_center_point_round_trip(layout: HexLayout) -> None:
    for coord in get_hexes_in_radius(HexCoord(1, -2), 4):
        assert layout.point_to_hex(layout.hex_to_point(coord)) == coord


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_center_fractional_is_integral(layout: HexLayout) -> None:
    coord = HexCoord(-3, 2)
    assert layout.point_to_fractional(layout.hex_to_point(coord)) == pytest.approx((-3.0, 2.0))


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_points_inside_a_hex_map_to_that_hex(layout: HexLayout) -> None:
    """Points at 80% of the way from the center to each corner stay inside."""
    coord = HexCoord(2, 3)
    center = layout.hex_to_point(coord)
    for corner in layout.get_corners(coord):
        assert layout.point_to_hex(center + (corner - center) * 0.8) == coord


# --- Corners ---

@pytest.mark.parametrize("layout", [POINTY_UNIT, FLAT_UNIT])
def test_regular_corners_are_at_size_distance(layout: HexLayout) -> None:
    coord = HexCoord(1, 1)
    center = layout.hex_to_point(coord)
    corners = layout.get_corners(coord)
    assert len(corners) == 6
    for corner in corners:
        assert corner.distance_to(center) == pytest.approx(1.0)


def test_pointy_has_corners_at_top_and_bottom() -> None:
    corners = POINTY_UNIT.get_corners(HexCoord(0, 0))
    assert any(points_are_close(corner, Vec2(0.0, 1.0)) for corner in corners)
    assert any(points_are_close(corner, Vec2(0.0, -1.0)) for corner in corners)


def test_flat_has_corners_at_left_and_right() -> None:
    corners = FLAT_UNIT.get_corners(HexCoord(0, 0))
    assert any(points_are_close(corner, Vec2(1.0, 0.0)) for corner in corners)
    assert any(points_are_close(corner, Vec2(-1.0, 0.0)) for corner in corners)


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_adjacent_hexes_share_two_corners(layout: HexLayout) -> None:
    coord = HexCoord(0, 0)
    corners = layout.get_corners(coord)
    for neighbor in coord.get_neighbors():
        shared = 0
        for neighbor_corner in layout.get_corners(neighbor):
            for corner in corners:
                if points_are_close(neighbor_corner, corner):
                    shared += 1
        assert shared == 2


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_corners_are_clockwise(layout: HexLayout) -> None:
    """
    Corners follow the grid's clockwise direction order. In the y-up world, a
    clockwise polygon has a negative shoelace sum.
    """
    assert get_signed_area(layout.get_corners(HexCoord(0, 0))) < 0


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_edge_ends_follow_the_directions(layout: HexLayout) -> None:
    """The middle of an edge is halfway to the neighbor in its direction."""
    coord = HexCoord(1, -2)
    ends = layout.get_edge_ends(coord)
    center = layout.hex_to_point(coord)
    for direction in range(6):
        middle = (ends[direction - 1] + ends[direction]) / 2.0
        neighbor = layout.hex_to_point(coord.get_neighbor(direction))
        assert_points_close(middle, (center + neighbor) / 2.0)


# --- Grid orientation in the world ---

@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_map_rows_run_downward_and_columns_run_right(layout: HexLayout) -> None:
    """
    A grid appears in the y-up world as it is stored: each successive row is
    lower (smaller y) and each successive column is further right (larger x).
    """
    convention = OffsetConvention(layout.orientation, odd_lines_shifted=True)
    for col in range(4):
        for row in range(4):
            here = layout.hex_to_point(convention.to_axial(col, row))
            next_row = layout.hex_to_point(convention.to_axial(col, row + 1))
            next_col = layout.hex_to_point(convention.to_axial(col + 1, row))
            assert next_row.y < here.y
            assert next_col.x > here.x


def test_pointy_lower_right_neighbor_is_lower_and_right() -> None:
    """Direction 1 is the lower right neighbor on a pointy-top grid."""
    point = POINTY_UNIT.hex_to_point(HexCoord(0, 0).get_neighbor(1))
    assert point.x > 0.0
    assert point.y < 0.0
