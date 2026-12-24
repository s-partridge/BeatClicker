"""Tests for conversion between offset and axial hex coordinates."""

import pytest

from beatclicker.engine.hex import (
    HexCoord,
    HexOrientation,
    OffsetConvention,
    get_hexes_in_radius,
)

POINTY_ODD = OffsetConvention(HexOrientation.POINTY, odd_lines_shifted=True)
POINTY_EVEN = OffsetConvention(HexOrientation.POINTY, odd_lines_shifted=False)
FLAT_ODD = OffsetConvention(HexOrientation.FLAT, odd_lines_shifted=True)
FLAT_EVEN = OffsetConvention(HexOrientation.FLAT, odd_lines_shifted=False)
ALL_CONVENTIONS = [POINTY_ODD, POINTY_EVEN, FLAT_ODD, FLAT_EVEN]

# Neighbor offsets (dcol, drow) derived from the geometry of each layout.
#
# Pointy-top: a shifted row sits half a hex right of its unshifted neighbors.
# From an unshifted row, the adjacent rows' neighbors are at columns c-1 and c.
# From a shifted row, they are at columns c and c+1.
POINTY_FROM_UNSHIFTED = {(1, 0), (-1, 0), (-1, -1), (0, -1), (-1, 1), (0, 1)}
POINTY_FROM_SHIFTED = {(1, 0), (-1, 0), (0, -1), (1, -1), (0, 1), (1, 1)}

# Flat-top: a shifted column sits half a hex below its unshifted neighbors.
# From an unshifted column, the adjacent columns' neighbors are at rows r-1
# and r. From a shifted column, they are at rows r and r+1.
FLAT_FROM_UNSHIFTED = {(0, 1), (0, -1), (-1, -1), (-1, 0), (1, -1), (1, 0)}
FLAT_FROM_SHIFTED = {(0, 1), (0, -1), (-1, 0), (-1, 1), (1, 0), (1, 1)}

# Offset positions covering both parities and negative indices
SAMPLE_POSITIONS = [(0, 0), (3, 0), (0, 3), (4, 5), (5, 4), (-1, -1), (-3, 2), (2, -3), (-4, -6)]


def get_offset_neighbors(convention: OffsetConvention, col: int, row: int) -> set[tuple[int, int]]:
    """Get neighbor offsets (dcol, drow) by converting through axial."""
    neighbors = set()
    for neighbor in convention.to_axial(col, row).get_neighbors():
        neighbor_col, neighbor_row = convention.from_axial(neighbor)
        neighbors.add((neighbor_col - col, neighbor_row - row))
    return neighbors


def render_footprint(convention: OffsetConvention, center_col: int, center_row: int,
                     radius: int, width: int, height: int) -> list[str]:
    """Render a hex-radius area as rows of '#' and '-' in offset coordinates."""
    center = convention.to_axial(center_col, center_row)
    covered = {convention.from_axial(coord) for coord in get_hexes_in_radius(center, radius)}
    rows = []
    for row in range(height):
        rows.append("".join("#" if (col, row) in covered else "-" for col in range(width)))
    return rows


# --- Neighbor geometry ---

@pytest.mark.parametrize("col, row", SAMPLE_POSITIONS)
def test_pointy_neighbors(col: int, row: int) -> None:
    for convention in (POINTY_ODD, POINTY_EVEN):
        expected = POINTY_FROM_SHIFTED if convention.is_line_shifted(row) else POINTY_FROM_UNSHIFTED
        assert get_offset_neighbors(convention, col, row) == expected


@pytest.mark.parametrize("col, row", SAMPLE_POSITIONS)
def test_flat_neighbors(col: int, row: int) -> None:
    for convention in (FLAT_ODD, FLAT_EVEN):
        expected = FLAT_FROM_SHIFTED if convention.is_line_shifted(col) else FLAT_FROM_UNSHIFTED
        assert get_offset_neighbors(convention, col, row) == expected


# --- Round trips ---

@pytest.mark.parametrize("convention", ALL_CONVENTIONS)
def test_offset_round_trip(convention: OffsetConvention) -> None:
    for col in range(-5, 6):
        for row in range(-5, 6):
            assert convention.from_axial(convention.to_axial(col, row)) == (col, row)


@pytest.mark.parametrize("convention", ALL_CONVENTIONS)
def test_axial_round_trip(convention: OffsetConvention) -> None:
    for q in range(-5, 6):
        for r in range(-5, 6):
            coord = HexCoord(q, r)
            assert convention.to_axial(*convention.from_axial(coord)) == coord


# --- Line shifting ---

def test_is_line_shifted_odd() -> None:
    assert [POINTY_ODD.is_line_shifted(index) for index in (-2, -1, 0, 1, 2, 3)] == \
        [False, True, False, True, False, True]


def test_is_line_shifted_even() -> None:
    assert [POINTY_EVEN.is_line_shifted(index) for index in (-2, -1, 0, 1, 2, 3)] == \
        [True, False, True, False, True, False]


@pytest.mark.parametrize("line_index, is_shifted, expected_odd_shifted", [
    (0, False, True),
    (0, True, False),
    (5, True, True),
    (5, False, False),
    (4, True, False),
    (-3, True, True),
])
def test_from_shifted_line(line_index: int, is_shifted: bool, expected_odd_shifted: bool) -> None:
    convention = OffsetConvention.from_shifted_line(HexOrientation.POINTY, line_index, is_shifted)
    assert convention.odd_lines_shifted == expected_odd_shifted
    assert convention.is_line_shifted(line_index) == is_shifted


def test_unshifted_line_zero_matches_axial() -> None:
    for col in range(-3, 4):
        assert POINTY_ODD.to_axial(col, 0) == HexCoord(col, 0)
        assert FLAT_ODD.to_axial(0, col) == HexCoord(0, col)


# --- Map format footprints ---

def test_radius_two_footprint_with_unshifted_first_row() -> None:
    """Matches the planet footprint example in the Space Game map format spec."""
    assert render_footprint(POINTY_ODD, 2, 2, 2, 5, 5) == [
        "-###-",
        "####-",
        "#####",
        "####-",
        "-###-",
    ]


def test_radius_two_footprint_with_shifted_first_row() -> None:
    assert render_footprint(POINTY_EVEN, 2, 2, 2, 5, 5) == [
        "-###-",
        "-####",
        "#####",
        "-####",
        "-###-",
    ]


def test_footprint_shape_is_independent_of_placement_row() -> None:
    """Moving an area by whole hexes in axial space never changes its shape."""
    shape = get_hexes_in_radius(HexCoord(0, 0), 2)
    for anchor_col, anchor_row in [(10, 10), (10, 11), (11, 10), (-3, -5)]:
        anchor = POINTY_ODD.to_axial(anchor_col, anchor_row)
        placed = {anchor + offset for offset in shape}
        assert placed == set(get_hexes_in_radius(anchor, 2))
