"""Tests for building hex maps into boards and the loader's output."""

from pathlib import Path

import pytest

from beatclicker.engine.hex import HexOrientation
from beatclicker.engine.hexmap import (
    HexMap,
    HexMapError,
    LineOffset,
    load_hexmap,
    load_hexmap_file,
)
from tests.hexmap_helpers import SPEC_EXAMPLE, make_file, stamp, tile


def tiles_by_position(hexmap: HexMap) -> dict[tuple[int, int], str]:
    """Get each board hex's tile name, by position."""
    return {position: board_hex.tile.name for position, board_hex in hexmap.board.items()}


def objects_by_position(hexmap: HexMap) -> dict[tuple[int, int], tuple[int, ...]]:
    """Get each board hex's object numbers, by position."""
    return {position: board_hex.objects for position, board_hex in hexmap.board.items()}


def make_rows(width: int, height: int, placements: dict[tuple[int, int], str]) -> list[str]:
    """Rows of space tiles ("s"), with stamp codes at the given positions."""
    rows = []
    for row in range(height):
        codes = [placements.get((col, row), "s") for col in range(width)]
        rows.append(" ".join(codes))
    return rows


# The planet in the specification's example: a radius-2 hexagon centered on
# column 3, row 1 of a 7 x 4 map whose second row is shifted. Its top row
# would fall on row -1, outside the map, and is clipped.
EXAMPLE_PLANET_HEXES = (
    (2, 0), (3, 0), (4, 0), (5, 0),
    (1, 1), (2, 1), (3, 1), (4, 1), (5, 1),
    (2, 2), (3, 2), (4, 2), (5, 2),
    (2, 3), (3, 3), (4, 3),
)

# A radius-1 hexagon drawn with its first row shifted. Its center, the
# default origin, is on an unshifted row.
HEXAGON_OFFSET_FIRST = ["g g -", "g g g", "g g -"]


# --- The specification's example ---

class TestSpecExample:
    def test_settings(self) -> None:
        hexmap = load_hexmap(SPEC_EXAMPLE)
        assert hexmap.orientation is HexOrientation.POINTY
        assert hexmap.offset is LineOffset.SECOND

    def test_board_covers_the_map(self) -> None:
        hexmap = load_hexmap(SPEC_EXAMPLE)
        assert set(hexmap.board) == {(col, row) for col in range(7) for row in range(4)}

    def test_board_is_sorted_by_row_then_column(self) -> None:
        positions = list(load_hexmap(SPEC_EXAMPLE).board)
        assert positions == [(col, row) for row in range(4) for col in range(7)]

    def test_planet_hexes_keep_their_shape(self) -> None:
        """
        The planet's origin is on an unshifted row of its own grid, but lands
        on a shifted row of the map.
        """
        planet = load_hexmap(SPEC_EXAMPLE).objects[0]
        assert planet.stamp.name == "planet"
        assert planet.hexes == EXAMPLE_PLANET_HEXES

    def test_planet_covers_later_rows_of_space(self) -> None:
        """Rows 2 and 3 of the map come after the planet's code, but are base tiles."""
        tiles = tiles_by_position(load_hexmap(SPEC_EXAMPLE))
        for position in EXAMPLE_PLANET_HEXES:
            assert tiles[position] == "surface"

    def test_other_hexes(self) -> None:
        hexmap = load_hexmap(SPEC_EXAMPLE)
        tiles = tiles_by_position(hexmap)
        assert tiles[(6, 3)] == "rock"
        assert tiles[(0, 0)] == "space"
        assert hexmap.board[(0, 0)].objects == ()

    def test_objects(self) -> None:
        planet, asteroid = load_hexmap(SPEC_EXAMPLE).objects
        assert (planet.number, planet.position) == (0, (3, 1))
        assert (asteroid.number, asteroid.stamp.name) == (1, "asteroid")
        assert asteroid.position == (6, 3)
        assert asteroid.hexes == ((6, 3),)

    def test_definitions_by_code_in_file_order(self) -> None:
        hexmap = load_hexmap(SPEC_EXAMPLE)
        assert list(hexmap.tiles) == ["s", "g", "r"]
        assert list(hexmap.stamps) == ["M", "P", "A"]
        assert hexmap.tiles["s"].properties == {"color": "#E9E9E9"}


# --- Placement ---

class TestPlacement:
    def test_stamp_code_cell_takes_the_origin_tile(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s P"]), *tile("s", "space"),
            *stamp("P", "pebble", ["g"]), *tile("g", "grit"),
        ))
        assert tiles_by_position(hexmap) == {(0, 0): "space", (1, 0): "grit"}

    def test_later_placement_wins_the_tile(self) -> None:
        """A covers columns 0 to 2 and B covers 1 to 3. B comes later."""
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s A B s"]), *tile("s", "space"),
            *stamp("A", "first", ["a a a"]), *tile("a", "alpha"),
            *stamp("B", "second", ["b b b"]), *tile("b", "beta"),
        ))
        assert tiles_by_position(hexmap) == {
            (0, 0): "alpha", (1, 0): "beta", (2, 0): "beta", (3, 0): "beta",
        }


# --- Positioning ---

class TestPositioning:
    @pytest.mark.parametrize("target, expected", [
        # An unshifted row of the map
        ((3, 2), {(2, 1), (3, 1), (2, 2), (3, 2), (4, 2), (2, 3), (3, 3)}),
        # A shifted row of the map
        ((3, 3), {(3, 2), (4, 2), (2, 3), (3, 3), (4, 3), (3, 4), (4, 4)}),
    ])
    def test_stamp_with_different_offset_keeps_its_shape(
            self, target: tuple[int, int], expected: set[tuple[int, int]]) -> None:
        """A hexagon drawn with offset first, placed in a map with offset second."""
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", make_rows(7, 6, {target: "H"})), *tile("s", "space"),
            *stamp("H", "hexagon", HEXAGON_OFFSET_FIRST, "offset first", "flag object"),
            *tile("g", "grit"),
        ))
        assert set(hexmap.objects[0].hexes) == expected

    @pytest.mark.parametrize("column_lines, expected", [
        # An unshifted column: the lower-right neighbor is in the same row
        (["s s", "s s", "D s", "s s"], ((2, 0), (3, 0))),
        # A shifted column: the lower-right neighbor is one row down
        (["s s", "D s", "s s", "s s"], ((1, 0), (2, 1))),
    ])
    def test_flat_top_positioning(self, column_lines: list[str],
                                  expected: tuple[tuple[int, int], ...]) -> None:
        """
        A flat-top pair: two cells side by side, the second a column to the
        right in a shifted column, so it is the first cell's lower-right
        neighbor.
        """
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M", "orientation flat",
            "stamp M map", "  size 4 2", "  tiles",
            *[f"    {line}" for line in column_lines],
            "  end", "end",
            *tile("s", "space"),
            "stamp D pair", "  size 2 1", "  flag object", "  tiles", "    g", "    g", "  end",
            "end",
            *tile("g", "grit"),
        ))
        assert hexmap.orientation is HexOrientation.FLAT
        assert hexmap.objects[0].hexes == expected


# --- Clipping ---

class TestClipping:
    def test_cells_on_null_are_clipped(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["- P s"]), *tile("s", "space"),
            *stamp("P", "bar", ["g g g"]), *tile("g", "grit"),
        ))
        assert tiles_by_position(hexmap) == {(1, 0): "grit", (2, 0): "grit"}

    def test_cells_past_the_edge_are_clipped(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s P"]), *tile("s", "space"),
            *stamp("P", "bar", ["g g g"]), *tile("g", "grit"),
        ))
        assert tiles_by_position(hexmap) == {(0, 0): "grit", (1, 0): "grit"}

    def test_noclip_extends_the_shape(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s P"], "flag noclip"), *tile("s", "space"),
            *stamp("P", "bar", ["g g g"]), *tile("g", "grit"),
        ))
        assert tiles_by_position(hexmap) == {(0, 0): "grit", (1, 0): "grit", (2, 0): "grit"}

    def test_object_with_every_hex_clipped_is_dropped(self) -> None:
        """
        C extends right of its origin, since it is noclip. Its object O lands
        two columns right of the map's only hex, and is clipped by the map.
        """
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["C"]), *tile("s", "space"),
            *stamp("C", "cluster", ["s s O"], "origin 0 0", "flag noclip"),
            *stamp("O", "outlier", ["g"], "flag object"), *tile("g", "grit"),
        ))
        assert tiles_by_position(hexmap) == {(0, 0): "space"}
        assert hexmap.objects == []


# --- Objects ---

class TestObjects:
    def test_membership_accumulates_where_objects_overlap(self) -> None:
        """A covers columns 0 to 2 and B covers 1 to 3. Shared hexes belong to both."""
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s A B s"]), *tile("s", "space"),
            *stamp("A", "first", ["a a a"], "flag object"), *tile("a", "alpha"),
            *stamp("B", "second", ["b b b"], "flag object"), *tile("b", "beta"),
        ))
        assert objects_by_position(hexmap) == {
            (0, 0): (0,), (1, 0): (0, 1), (2, 0): (0, 1), (3, 0): (1,),
        }
        first, second = hexmap.objects
        assert first.hexes == ((0, 0), (1, 0), (2, 0))
        assert second.hexes == ((1, 0), (2, 0), (3, 0))

    def test_nested_objects(self) -> None:
        """A planet object inside a system object: the inner object is created first."""
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s S s"]), *tile("s", "space"),
            *stamp("S", "system", ["s P s"], "flag object"),
            *stamp("P", "planet", ["g"], "flag object"), *tile("g", "grit"),
        ))
        assert objects_by_position(hexmap) == {(0, 0): (1,), (1, 0): (0, 1), (2, 0): (1,)}
        planet, system = hexmap.objects
        assert (planet.stamp.name, planet.position, planet.hexes) == ("planet", (1, 0), ((1, 0),))
        assert (system.stamp.name, system.position) == ("system", (1, 0))
        assert system.hexes == ((0, 0), (1, 0), (2, 0))

    def test_placed_twice_makes_two_objects(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["P s P"]), *tile("s", "space"),
            *stamp("P", "pebble", ["g"], "flag object"), *tile("g", "grit"),
        ))
        first, second = hexmap.objects
        assert (first.number, first.position) == (0, (0, 0))
        assert (second.number, second.position) == (1, (2, 0))


# --- Settings ---

class TestSettings:
    def test_offset_is_the_roots_own(self) -> None:
        hexmap = load_hexmap(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s"], "offset first"), *tile("s", "space"),
        ))
        assert hexmap.offset is LineOffset.FIRST


# --- Loading ---

class TestLoading:
    def test_load_from_file(self, tmp_path: Path) -> None:
        path = tmp_path / "map.hexmap"
        path.write_text(make_file(
            "hexmap 1", "root M",
            *stamp("M", "map", ["s"]), *tile("s", "space", 'label="Étoile"'),
        ), encoding="utf-8")
        assert load_hexmap_file(path).tiles["s"].properties["label"] == "Étoile"

    def test_file_that_is_not_utf8(self, tmp_path: Path) -> None:
        path = tmp_path / "map.hexmap"
        path.write_bytes(b"hexmap 1\nroot \xff\n")
        with pytest.raises(HexMapError) as caught:
            load_hexmap_file(path)
        assert "not valid UTF-8" in caught.value.reason

    def test_errors_from_validation_are_raised(self) -> None:
        with pytest.raises(HexMapError) as caught:
            load_hexmap(make_file("hexmap 1", *stamp("M", "map", ["s"]), *tile("s", "space")))
        assert "no root line" in caught.value.reason
