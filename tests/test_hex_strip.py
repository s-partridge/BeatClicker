"""Tests for grouping hexes into strips."""

import pytest

from beatclicker.engine.hex import (
    HexCoord,
    HexLayout,
    HexOrientation,
    build_hex_strips,
    get_hexes_in_radius,
)
from beatclicker.engine.math import Vec2

POINTY = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))
FLAT = HexLayout(HexOrientation.FLAT, Vec2(2.0, 1.5), Vec2(5.0, -3.0))
LAYOUTS = [POINTY, FLAT]


# --- Grouping ---

def test_no_hexes_makes_no_strips() -> None:
    assert build_hex_strips(POINTY, []) == []


def test_pointy_strips_run_along_rows() -> None:
    hexes = [HexCoord(q, r) for q in range(3) for r in range(2)]
    strips = build_hex_strips(POINTY, hexes)
    assert [strip.coords for strip in strips] == [
        [HexCoord(0, 0), HexCoord(1, 0), HexCoord(2, 0)],
        [HexCoord(0, 1), HexCoord(1, 1), HexCoord(2, 1)],
    ]


def test_flat_strips_run_along_columns() -> None:
    hexes = [HexCoord(q, r) for r in range(3) for q in range(2)]
    strips = build_hex_strips(FLAT, hexes)
    assert [strip.coords for strip in strips] == [
        [HexCoord(0, 0), HexCoord(0, 1), HexCoord(0, 2)],
        [HexCoord(1, 0), HexCoord(1, 1), HexCoord(1, 2)],
    ]


def test_gap_splits_a_strip() -> None:
    strips = build_hex_strips(POINTY, [HexCoord(3, 0), HexCoord(0, 0), HexCoord(1, 0)])
    assert [strip.coords for strip in strips] == [
        [HexCoord(0, 0), HexCoord(1, 0)],
        [HexCoord(3, 0)],
    ]


def test_long_lines_are_split_at_the_maximum_length() -> None:
    strips = build_hex_strips(POINTY, [HexCoord(q, 0) for q in range(7)], max_length=3)
    assert [len(strip.coords) for strip in strips] == [3, 3, 1]


def test_duplicate_hexes_are_ignored() -> None:
    strips = build_hex_strips(POINTY, [HexCoord(0, 0), HexCoord(0, 0)])
    assert [strip.coords for strip in strips] == [[HexCoord(0, 0)]]


# --- Points ---

@pytest.mark.parametrize("layout", LAYOUTS)
def test_sides_hold_every_corner_of_every_hex(layout: HexLayout) -> None:
    """Hex i's corners are at positions 2i through 2i + 2 on both sides."""
    for strip in build_hex_strips(layout, get_hexes_in_radius(HexCoord(0, 0), 2)):
        assert len(strip.first_side) == len(strip.second_side) == 2 * len(strip.coords) + 1
        for index, coord in enumerate(strip.coords):
            position = slice(2 * index, 2 * index + 3)
            points = strip.first_side[position] + strip.second_side[position]
            for corner in layout.get_corners(coord):
                assert any(point == pytest.approx(corner.to_tuple()) for point in points)


def test_pointy_first_side_is_the_top() -> None:
    strip = build_hex_strips(POINTY, [HexCoord(0, 0)])[0]
    assert all(y > 0.0 for _, y in strip.first_side)
    assert all(y < 0.0 for _, y in strip.second_side)


def test_flat_first_side_is_the_right() -> None:
    strip = build_hex_strips(FLAT, [HexCoord(0, 0)])[0]
    assert all(x > FLAT.origin.x for x, _ in strip.first_side)
    assert all(x < FLAT.origin.x for x, _ in strip.second_side)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_neighbors_share_the_edge_they_are_listed_for(layout: HexLayout) -> None:
    """The hex across edge i has both of the edge's ends, points i and i + 1, as corners."""
    for strip in build_hex_strips(layout, get_hexes_in_radius(HexCoord(0, 0), 1)):
        for side, neighbors in [(strip.first_side, strip.first_neighbors),
                                (strip.second_side, strip.second_neighbors)]:
            assert len(neighbors) == len(side) - 1
            for index, neighbor in enumerate(neighbors):
                corners = [corner.to_tuple() for corner in layout.get_corners(neighbor)]
                for point in side[index:index + 2]:
                    assert any(corner == pytest.approx(point) for corner in corners)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_bounds_cover_the_strip_exactly(layout: HexLayout) -> None:
    for strip in build_hex_strips(layout, get_hexes_in_radius(HexCoord(1, -1), 1)):
        corners = [corner for coord in strip.coords for corner in layout.get_corners(coord)]
        assert strip.minimum.to_tuple() == pytest.approx(
            (min(corner.x for corner in corners), min(corner.y for corner in corners)))
        assert strip.maximum.to_tuple() == pytest.approx(
            (max(corner.x for corner in corners), max(corner.y for corner in corners)))
