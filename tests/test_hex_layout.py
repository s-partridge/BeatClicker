"""Tests for mapping between hex coordinates and 2D layout points."""

import math

import pytest

from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius

SQRT3 = math.sqrt(3.0)

POINTY_UNIT = HexLayout(HexOrientation.POINTY, (1.0, 1.0))
FLAT_UNIT = HexLayout(HexOrientation.FLAT, (1.0, 1.0))

# Layouts with non-uniform size and a non-zero origin
POINTY_STRETCHED = HexLayout(HexOrientation.POINTY, (16.0, 18.0), (100.0, 50.0))
FLAT_STRETCHED = HexLayout(HexOrientation.FLAT, (20.0, 12.0), (-40.0, 7.5))
ALL_LAYOUTS = [POINTY_UNIT, FLAT_UNIT, POINTY_STRETCHED, FLAT_STRETCHED]


def get_signed_area(points: list[tuple[float, float]]) -> float:
    """Compute twice the signed area of a polygon (shoelace formula)."""
    total = 0.0
    for index, (x1, y1) in enumerate(points):
        x2, y2 = points[(index + 1) % len(points)]
        total += x1 * y2 - x2 * y1
    return total


# --- Centers ---

@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_origin_hex_is_at_layout_origin(layout: HexLayout) -> None:
    assert layout.hex_to_point(HexCoord(0, 0)) == pytest.approx(layout.origin)


@pytest.mark.parametrize("coord, expected", [
    (HexCoord(1, 0), (SQRT3, 0.0)),
    (HexCoord(0, 1), (SQRT3 / 2.0, 1.5)),
    (HexCoord(-1, 1), (-SQRT3 / 2.0, 1.5)),
])
def test_pointy_centers(coord: HexCoord, expected: tuple[float, float]) -> None:
    assert POINTY_UNIT.hex_to_point(coord) == pytest.approx(expected)


@pytest.mark.parametrize("coord, expected", [
    (HexCoord(1, 0), (1.5, SQRT3 / 2.0)),
    (HexCoord(0, 1), (0.0, SQRT3)),
    (HexCoord(1, -1), (1.5, -SQRT3 / 2.0)),
])
def test_flat_centers(coord: HexCoord, expected: tuple[float, float]) -> None:
    assert FLAT_UNIT.hex_to_point(coord) == pytest.approx(expected)


@pytest.mark.parametrize("layout", [POINTY_UNIT, FLAT_UNIT])
def test_regular_neighbor_spacing(layout: HexLayout) -> None:
    center = HexCoord(2, -1)
    center_x, center_y = layout.hex_to_point(center)
    for neighbor in center.get_neighbors():
        x, y = layout.hex_to_point(neighbor)
        assert math.hypot(x - center_x, y - center_y) == pytest.approx(SQRT3)


def test_size_scales_each_axis_independently() -> None:
    layout = HexLayout(HexOrientation.POINTY, (2.0, 3.0))
    assert layout.hex_to_point(HexCoord(0, 1)) == pytest.approx((SQRT3, 4.5))


# --- Point to hex ---

@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_center_point_round_trip(layout: HexLayout) -> None:
    for coord in get_hexes_in_radius(HexCoord(1, -2), 4):
        assert layout.point_to_hex(*layout.hex_to_point(coord)) == coord


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_center_fractional_is_integral(layout: HexLayout) -> None:
    coord = HexCoord(-3, 2)
    assert layout.point_to_fractional(*layout.hex_to_point(coord)) == pytest.approx((-3.0, 2.0))


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_points_inside_a_hex_map_to_that_hex(layout: HexLayout) -> None:
    """Points at 80% of the way from the center to each corner stay inside."""
    coord = HexCoord(2, 3)
    center_x, center_y = layout.hex_to_point(coord)
    for corner_x, corner_y in layout.get_corners(coord):
        x = center_x + 0.8 * (corner_x - center_x)
        y = center_y + 0.8 * (corner_y - center_y)
        assert layout.point_to_hex(x, y) == coord


# --- Corners ---

@pytest.mark.parametrize("layout", [POINTY_UNIT, FLAT_UNIT])
def test_regular_corners_are_at_size_distance(layout: HexLayout) -> None:
    coord = HexCoord(1, 1)
    center_x, center_y = layout.hex_to_point(coord)
    corners = layout.get_corners(coord)
    assert len(corners) == 6
    for x, y in corners:
        assert math.hypot(x - center_x, y - center_y) == pytest.approx(1.0)


def test_pointy_has_corner_at_top() -> None:
    corners = POINTY_UNIT.get_corners(HexCoord(0, 0))
    assert any(x == pytest.approx(0.0) and y == pytest.approx(-1.0) for x, y in corners)


def test_flat_has_corner_at_right() -> None:
    corners = FLAT_UNIT.get_corners(HexCoord(0, 0))
    assert any(x == pytest.approx(1.0) and y == pytest.approx(0.0) for x, y in corners)


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_adjacent_hexes_share_two_corners(layout: HexLayout) -> None:
    coord = HexCoord(0, 0)
    corners = layout.get_corners(coord)
    for neighbor in coord.get_neighbors():
        shared = 0
        for x, y in layout.get_corners(neighbor):
            for corner_x, corner_y in corners:
                if x == pytest.approx(corner_x) and y == pytest.approx(corner_y):
                    shared += 1
        assert shared == 2


@pytest.mark.parametrize("layout", ALL_LAYOUTS)
def test_corners_are_clockwise_on_screen(layout: HexLayout) -> None:
    """
    With y increasing downward, a polygon that appears clockwise has a
    positive shoelace sum.
    """
    assert get_signed_area(layout.get_corners(HexCoord(0, 0))) > 0
