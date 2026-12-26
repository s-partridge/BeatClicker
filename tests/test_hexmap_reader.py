"""Tests for reading hex map files into definitions."""

import pytest

from beatclicker.engine.hex import HexOrientation
from beatclicker.engine.hexmap import HexMapError, LineOffset, read_hexmap


def make_file(*lines: str) -> str:
    """Join lines into file text. Line N of the file is argument N."""
    return "\n".join(lines) + "\n"


def assert_error(text: str, line: int | None, fragment: str) -> None:
    """Assert that reading fails on the given line with a matching reason."""
    with pytest.raises(HexMapError) as caught:
        read_hexmap(text)
    assert caught.value.line == line
    assert fragment in caught.value.reason


# A one-tile stamp, for tests that need a complete block
ONE_CELL_STAMP = ("stamp M map", "  size 1 1", "  tiles", "    s", "  end", "end")


# --- Header ---

class TestHeader:
    def test_defaults(self) -> None:
        settings = read_hexmap(make_file("hexmap 1", "root M")).settings
        assert settings.root == "M"
        assert settings.orientation is HexOrientation.POINTY
        assert settings.offset is LineOffset.SECOND
        assert settings.code_width == 1

    def test_values(self) -> None:
        settings = read_hexmap(make_file(
            "hexmap 1", "orientation flat", "offset first", "code_width 1", "root M",
        )).settings
        assert settings.orientation is HexOrientation.FLAT
        assert settings.offset is LineOffset.FIRST
        assert settings.code_width == 1

    def test_root_is_optional_while_reading(self) -> None:
        """A missing root is checked after reading, not by the reader."""
        assert read_hexmap(make_file("hexmap 1")).settings.root is None


# --- Lines ---

class TestLines:
    def test_comments_and_blank_lines_are_ignored(self) -> None:
        document = read_hexmap(make_file(
            "hexmap 1 ; the format version",
            "",
            "; a whole-line comment",
            "tile s space ; a trailing comment",
            "end",
        ))
        assert [tile.code for tile in document.tiles] == ["s"]

    def test_semicolon_inside_quotes_is_not_a_comment(self) -> None:
        document = read_hexmap(make_file(
            "hexmap 1", "tile s space", '  property note="a ; b"', "end",
        ))
        assert document.tiles[0].properties["note"] == "a ; b"

    def test_indentation_and_spacing_are_cosmetic(self) -> None:
        document = read_hexmap(make_file(
            "   hexmap    1", "tile   s       space", "      end",
        ))
        assert document.tiles[0].name == "space"


# --- Tiles and properties ---

class TestTiles:
    def test_tile_with_properties(self) -> None:
        tile = read_hexmap(make_file(
            "hexmap 1",
            "tile s space",
            "  property color=#E9E9E9",
            '  property label="Deep Space"',
            "end",
        )).tiles[0]
        assert (tile.code, tile.name, tile.line) == ("s", "space", 2)
        assert tile.properties == {"color": "#E9E9E9", "label": "Deep Space"}

    def test_quoted_value_escapes(self) -> None:
        tile = read_hexmap(make_file(
            "hexmap 1", "tile s space", r'  property label="say \"hi\" \\ there"', "end",
        )).tiles[0]
        assert tile.properties["label"] == 'say "hi" \\ there'

    def test_empty_value(self) -> None:
        tile = read_hexmap(make_file("hexmap 1", "tile s space", "  property note=", "end")).tiles[0]
        assert tile.properties["note"] == ""


# --- Stamps ---

class TestStamps:
    def test_stamp_settings(self) -> None:
        stamp = read_hexmap(make_file(
            "hexmap 1",
            "stamp P planet",
            "  size 3 2",
            "  origin 1 0",
            "  offset first",
            "  flag object",
            "  flag noclip",
            "  flag object",
            "  property image=planet.png",
            "  tiles",
            "    s s s",
            "    s s s",
            "  end",
            "end",
        )).stamps[0]
        assert (stamp.code, stamp.name, stamp.line) == ("P", "planet", 2)
        assert stamp.size == (3, 2)
        assert stamp.origin == (1, 0)
        assert stamp.origin_line == 4
        assert stamp.offset is LineOffset.FIRST
        assert stamp.flags == {"object", "noclip"}
        assert stamp.properties == {"image": "planet.png"}

    def test_stamp_without_offset_uses_header_offset(self) -> None:
        stamp = read_hexmap(make_file("hexmap 1", "offset first", *ONE_CELL_STAMP)).stamps[0]
        assert stamp.offset is LineOffset.FIRST

    def test_stamp_without_origin(self) -> None:
        stamp = read_hexmap(make_file("hexmap 1", *ONE_CELL_STAMP)).stamps[0]
        assert stamp.origin is None

    def test_definitions_keep_file_order(self) -> None:
        document = read_hexmap(make_file(
            "hexmap 1",
            "tile a first", "end",
            *ONE_CELL_STAMP,
            "tile b second", "end",
        ))
        assert [tile.code for tile in document.tiles] == ["a", "b"]
        assert [stamp.code for stamp in document.stamps] == ["M"]


# --- Grids ---

class TestGrids:
    def test_pointy_grid_lines_are_rows(self) -> None:
        stamp = read_hexmap(make_file(
            "hexmap 1",
            "stamp M map",
            "  size 3 2",
            "  tiles",
            "    a b -",
            "     b a a",
            "  end",
            "end",
        )).stamps[0]
        assert stamp.grid == {
            (0, 0): "a", (1, 0): "b", (2, 0): None,
            (0, 1): "b", (1, 1): "a", (2, 1): "a",
        }
        assert stamp.cell_lines[(2, 0)] == 5
        assert stamp.cell_lines[(0, 1)] == 6

    def test_flat_grid_lines_are_columns(self) -> None:
        stamp = read_hexmap(make_file(
            "hexmap 1",
            "orientation flat",
            "stamp M map",
            "  size 2 3",
            "  tiles",
            "    a b c",
            "    d e f",
            "  end",
            "end",
        )).stamps[0]
        assert stamp.grid == {
            (0, 0): "a", (0, 1): "b", (0, 2): "c",
            (1, 0): "d", (1, 1): "e", (1, 2): "f",
        }

    def test_spacing_between_codes_is_irrelevant(self) -> None:
        spaced = read_hexmap(make_file(
            "hexmap 1", "stamp M map", "  size 3 1", "  tiles", "    a   b -", "  end", "end",
        )).stamps[0]
        packed = read_hexmap(make_file(
            "hexmap 1", "stamp M map", "  size 3 1", "  tiles", "ab-", "  end", "end",
        )).stamps[0]
        assert spaced.grid == packed.grid

    def test_blank_and_comment_lines_inside_grid_are_skipped(self) -> None:
        stamp = read_hexmap(make_file(
            "hexmap 1",
            "stamp M map",
            "  size 1 2",
            "  tiles",
            "    a",
            "",
            "    ; a comment",
            "    b ; trailing",
            "  end",
            "end",
        )).stamps[0]
        assert stamp.grid == {(0, 0): "a", (0, 1): "b"}


# --- Errors while reading ---

class TestStructureErrors:
    def test_empty_file(self) -> None:
        assert_error("", None, "empty")

    def test_first_line_must_be_hexmap(self) -> None:
        assert_error(make_file("root M"), 1, "first line")

    def test_unsupported_version(self) -> None:
        assert_error(make_file("hexmap 2"), 1, "Unsupported format version 2")

    def test_unknown_keyword(self) -> None:
        assert_error(make_file("hexmap 1", "banana"), 2, "Unknown keyword banana")

    def test_keyword_outside_its_place(self) -> None:
        assert_error(make_file("hexmap 1", "size 1 1"), 2, "size is not allowed here")

    def test_header_after_definition(self) -> None:
        assert_error(make_file("hexmap 1", "tile s space", "end", "root M"), 4,
                     "Header lines must come before")

    def test_repeated_header_line(self) -> None:
        assert_error(make_file("hexmap 1", "root M", "root N"), 3, "more than once")

    def test_unclosed_tile_block(self) -> None:
        assert_error(make_file("hexmap 1", "tile s space", "  property a=1"), 2, "not closed")

    def test_unclosed_stamp_block(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  size 1 1", "  tiles", "    s"), 2,
                     "not closed")


class TestHeaderErrors:
    def test_bad_orientation(self) -> None:
        assert_error(make_file("hexmap 1", "orientation round"), 2, "orientation must be")

    def test_bad_offset(self) -> None:
        assert_error(make_file("hexmap 1", "offset third"), 2, "offset must be")

    def test_code_width_not_whole(self) -> None:
        assert_error(make_file("hexmap 1", "code_width wide"), 2, "whole number")

    def test_unsupported_code_width(self) -> None:
        assert_error(make_file("hexmap 1", "code_width 2"), 2, "Unsupported code width 2")

    def test_bad_root_code(self) -> None:
        assert_error(make_file("hexmap 1", "root MM", "tile s space", "end"), 2, "Code 'MM'")


class TestPropertyErrors:
    def test_property_without_equals(self) -> None:
        assert_error(make_file("hexmap 1", "tile s space", "  property color"), 3, "no =")

    def test_unclosed_quote(self) -> None:
        assert_error(make_file("hexmap 1", "tile s space", '  property a="open'), 3, "not closed")

    def test_repeated_property(self) -> None:
        assert_error(make_file(
            "hexmap 1", "tile s space", "  property a=1", "  property a=2", "end",
        ), 4, "more than once")

    def test_bad_property_name(self) -> None:
        assert_error(make_file("hexmap 1", "tile s space", "  property c@lor=1"), 3, "Name")


class TestCodeAndNameErrors:
    def test_code_too_long(self) -> None:
        assert_error(make_file("hexmap 1", "tile ss space"), 2, "Code 'ss'")

    def test_code_not_alphanumeric(self) -> None:
        assert_error(make_file("hexmap 1", "tile $ space"), 2, "Code '$'")

    def test_name_with_bad_character(self) -> None:
        assert_error(make_file("hexmap 1", "tile s sp@ce"), 2, "Name 'sp@ce'")

    def test_name_may_begin_with_digit_and_use_hyphens(self) -> None:
        tile = read_hexmap(make_file("hexmap 1", "tile s 3d-space_tile", "end")).tiles[0]
        assert tile.name == "3d-space_tile"


class TestStampErrors:
    def test_size_less_than_one(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  size 0 1"), 3, "at least 1")

    def test_size_not_whole(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  size a 1"), 3, "two whole numbers")

    def test_origin_not_whole(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  origin x 1"), 3, "two whole numbers")

    def test_repeated_size(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  size 1 1", "  size 1 1"), 4,
                     "more than once")

    def test_tiles_before_size(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  tiles"), 3, "after size")

    def test_unknown_flag(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  flag shiny"), 3, "Unknown flag shiny")

    def test_stamp_without_size(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "end"), 2, "has no size")

    def test_stamp_without_grid(self) -> None:
        assert_error(make_file("hexmap 1", "stamp M map", "  size 1 1", "end"), 2, "has no grid")


class TestGridErrors:
    def test_grid_line_too_short(self) -> None:
        assert_error(make_file(
            "hexmap 1", "stamp M map", "  size 3 1", "  tiles", "    a b",
        ), 5, "need 3")

    def test_grid_line_too_long(self) -> None:
        assert_error(make_file(
            "hexmap 1", "stamp M map", "  size 2 1", "  tiles", "    a b c",
        ), 5, "need 2")

    def test_invalid_code_in_grid(self) -> None:
        assert_error(make_file(
            "hexmap 1", "stamp M map", "  size 2 1", "  tiles", "    a $",
        ), 5, "'$' is not a valid code")

    def test_extra_grid_line(self) -> None:
        assert_error(make_file(
            "hexmap 1", "stamp M map", "  size 1 1", "  tiles", "    a", "    b",
        ), 6, "Expected end")
