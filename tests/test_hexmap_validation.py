"""Tests for validating hex map definitions after reading."""

import string

import pytest

from beatclicker.engine.hexmap import (
    HexMapError,
    StampDefinition,
    TileDefinition,
    read_hexmap,
    validate_hexmap,
)
from beatclicker.engine.hexmap.validation import MAX_DEPTH


def make_file(*lines: str) -> str:
    """Join lines into file text. Line N of the file is argument N."""
    return "\n".join(lines) + "\n"


def tile(code: str, name: str) -> list[str]:
    """Lines for a tile with no properties."""
    return [f"tile {code} {name}", "end"]


def stamp(code: str, name: str, rows: list[str], *settings: str) -> list[str]:
    """Lines for a stamp. Its size comes from its rows."""
    width = len(rows[0].split())
    return [
        f"stamp {code} {name}",
        f"  size {width} {len(rows)}",
        *[f"  {setting}" for setting in settings],
        "  tiles",
        *[f"    {row}" for row in rows],
        "  end",
        "end",
    ]


def line_of(text: str, content: str, occurrence: int = 1) -> int:
    """Get the 1-based line number of a line, ignoring indentation."""
    seen = 0
    for index, line in enumerate(text.splitlines()):
        if line.strip() == content:
            seen += 1
            if seen == occurrence:
                return index + 1
    raise AssertionError(f"{content!r} not found")


def assert_invalid(text: str, line: int | None, fragment: str) -> None:
    """Assert that validation fails on the given line with a matching reason."""
    document = read_hexmap(text)
    with pytest.raises(HexMapError) as caught:
        validate_hexmap(document)
    assert caught.value.line == line
    assert fragment in caught.value.reason


# The example from the map format specification
SPEC_EXAMPLE = make_file(
    "hexmap 1",
    "root M",
    "orientation pointy",
    "offset second",
    "code_width 1",
    *stamp("M", "map", ["s s s s s s s", "s s s P s s s", "s s s s s s s", "s s s s s s A"]),
    "tile s space", "  property color=#E9E9E9", "end",
    *stamp("P", "planet", ["- g g g -", "g g g g -", "g g g g g", "g g g g -", "- g g g -"],
           "flag object"),
    "tile g surface", "  property color=#A0D76B", "end",
    *stamp("A", "asteroid", ["r"], "flag object"),
    "tile r rock", "  property color=#6699CC", "end",
)


# Single-character codes for chain stamps, in order. Every other letter and
# digit, so a chain can be up to 61 stamps long; "s" is the chain's tile.
CHAIN_CODES = [code for code in "1234567890" + string.ascii_letters if code != "s"]


def make_chain(length: int) -> str:
    """
    A file whose stamps are nested `length` levels deep: the first stamp
    places the second, and so on, and the last stamp holds a tile. The first
    stamp's code is "1" and its name is "level1".
    """
    lines = ["hexmap 1", "root 1", *tile("s", "space")]
    for level in range(1, length + 1):
        inner = CHAIN_CODES[level] if level < length else "s"
        lines.extend(stamp(CHAIN_CODES[level - 1], f"level{level}", [inner]))
    return make_file(*lines)


# --- Valid files ---

class TestValid:
    def test_spec_example_is_valid(self) -> None:
        definitions = validate_hexmap(read_hexmap(SPEC_EXAMPLE))
        assert set(definitions) == {"M", "s", "P", "g", "A", "r"}

    def test_definitions_are_indexed_by_code(self) -> None:
        definitions = validate_hexmap(read_hexmap(SPEC_EXAMPLE))
        assert isinstance(definitions["P"], StampDefinition)
        assert isinstance(definitions["g"], TileDefinition)
        assert definitions["P"].name == "planet"


# --- Codes and names ---

class TestCodesAndNames:
    def test_repeated_tile_code(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"), *tile("s", "void"),
                         *stamp("M", "map", ["s"]))
        assert_invalid(text, line_of(text, "tile s void"), "already used on line 3")

    def test_tile_and_stamp_share_code(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("M", "space"), *stamp("M", "map", ["M"]))
        assert_invalid(text, line_of(text, "stamp M map"), "Code 'M' is already used")

    def test_repeated_name(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"), *tile("t", "space"),
                         *stamp("M", "map", ["s"]))
        assert_invalid(text, line_of(text, "tile t space"), "Name 'space' is already used")

    def test_undefined_code_in_grid(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "map", ["s s", "s x"]))
        assert_invalid(text, line_of(text, "s x"), "Code 'x' is not defined")


# --- Root ---

class TestRoot:
    def test_missing_root(self) -> None:
        text = make_file("hexmap 1", *tile("s", "space"), *stamp("M", "map", ["s"]))
        assert_invalid(text, None, "no root line")

    def test_root_is_a_tile(self) -> None:
        text = make_file("hexmap 1", "root s", *tile("s", "space"), *stamp("M", "map", ["s"]))
        assert_invalid(text, 2, "not the code of a stamp")

    def test_root_is_undefined(self) -> None:
        text = make_file("hexmap 1", "root Q", *tile("s", "space"), *stamp("M", "map", ["s"]))
        assert_invalid(text, 2, "not the code of a stamp")

    def test_root_need_not_be_first_or_named_map(self) -> None:
        text = make_file("hexmap 1", "root B", *tile("s", "space"),
                         *stamp("A", "first", ["s"]), *stamp("B", "board", ["A"]))
        assert "B" in validate_hexmap(read_hexmap(text))


# --- Origins ---

class TestOrigins:
    @pytest.mark.parametrize("size, expected", [((1, 1), (0, 0)), ((5, 5), (2, 2)),
                                                ((4, 4), (1, 1)), ((4, 3), (1, 1))])
    def test_default_origin_is_center_rounded_to_top_left(self, size: tuple[int, int],
                                                          expected: tuple[int, int]) -> None:
        definition = StampDefinition("P", "planet", 1, size=size)
        assert definition.get_origin() == expected

    def test_explicit_origin_is_used(self) -> None:
        definition = StampDefinition("P", "planet", 1, size=(5, 5), origin=(0, 4))
        assert definition.get_origin() == (0, 4)

    def test_origin_outside_grid(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "map", ["s s"], "origin 2 0"))
        assert_invalid(text, line_of(text, "origin 2 0"), "outside the grid")

    def test_negative_origin(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "map", ["s s"], "origin -1 0"))
        assert_invalid(text, line_of(text, "origin -1 0"), "outside the grid")

    def test_origin_on_null(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "map", ["- s"], "origin 0 0"))
        assert_invalid(text, line_of(text, "origin 0 0"), "on a null cell")

    def test_null_center_needs_origin(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "ring", ["s s s", "s - s", "s s s"]))
        assert_invalid(text, line_of(text, "stamp M ring"), "center cell is null")

    def test_null_center_with_origin_is_valid(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "ring", ["s s s", "s - s", "s s s"], "origin 0 0"))
        assert "M" in validate_hexmap(read_hexmap(text))


# --- Cycles ---

class TestCycles:
    def test_stamp_containing_itself(self) -> None:
        text = make_file("hexmap 1", "root L", *stamp("L", "loop", ["L"]))
        assert_invalid(text, line_of(text, "stamp L loop"), "loop → loop")

    def test_cycle_through_another_stamp(self) -> None:
        text = make_file("hexmap 1", "root C", *tile("s", "space"),
                         *stamp("C", "cluster", ["s P"]), *stamp("P", "planet", ["s C"]))
        assert_invalid(text, line_of(text, "stamp C cluster"), "cluster → planet → cluster")

    def test_cycle_in_unplaced_stamp(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"), *stamp("M", "map", ["s"]),
                         *stamp("L", "loop", ["L"]))
        assert_invalid(text, line_of(text, "stamp L loop"), "loop → loop")

    def test_stamp_placed_twice_is_not_a_cycle(self) -> None:
        text = make_file("hexmap 1", "root M", *tile("s", "space"),
                         *stamp("M", "map", ["P P"]), *stamp("P", "planet", ["s"]))
        assert "M" in validate_hexmap(read_hexmap(text))


# --- Depth ---

class TestDepth:
    def test_max_depth_is_valid(self) -> None:
        assert "1" in validate_hexmap(read_hexmap(make_chain(MAX_DEPTH)))

    def test_one_level_too_deep_reports_the_outermost_stamp(self) -> None:
        text = make_chain(MAX_DEPTH + 1)
        assert_invalid(text, line_of(text, "stamp 1 level1"), "Stamp 1 is nested more than 8")

    def test_long_chain_is_rejected(self) -> None:
        """The deepest chain single-character codes can express."""
        document = read_hexmap(make_chain(len(CHAIN_CODES)))
        with pytest.raises(HexMapError) as caught:
            validate_hexmap(document)
        assert "more than 8 levels" in caught.value.reason

    def test_too_deep_unplaced_stamps(self) -> None:
        chain = make_chain(MAX_DEPTH + 1).replace("root 1", "root M")
        text = chain + make_file(*stamp("M", "map", ["s"]))
        with pytest.raises(HexMapError) as caught:
            validate_hexmap(read_hexmap(text))
        assert "more than 8 levels" in caught.value.reason
