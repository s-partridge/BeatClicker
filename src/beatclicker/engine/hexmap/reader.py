"""
Reading hex map files into definitions.

Follows the "Reading the File" section of docs/map-loading.md. Reading checks
that each line is well formed. It does not check how definitions refer to each
other; that is part of validation.

Functions:
    read_hexmap: Read a hex map file's text into a HexMapDocument
"""

from __future__ import annotations

import string
from enum import Enum, auto

from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.hexmap.definitions import (
    HexMapDocument,
    HexMapSettings,
    LineOffset,
    StampDefinition,
    TileDefinition,
)
from beatclicker.engine.hexmap.errors import HexMapError

# The format version this reader supports
SUPPORTED_VERSION = "1"

# Code widths this reader supports
SUPPORTED_CODE_WIDTHS = frozenset({1})

# Flags the format defines for stamps
KNOWN_FLAGS = frozenset({"object", "noclip"})

# Characters allowed in codes and names
_CODE_CHARACTERS = frozenset(string.ascii_letters + string.digits)
_NAME_CHARACTERS = _CODE_CHARACTERS | {"-", "_"}

# Keywords that may only appear in the header
_HEADER_KEYWORDS = frozenset({"root", "orientation", "offset", "code_width"})

# Every keyword the format defines
_KNOWN_KEYWORDS = _HEADER_KEYWORDS | {
    "hexmap", "tile", "stamp", "size", "origin", "flag", "property", "tiles", "end",
}


class _State(Enum):
    """
    Where the reader is in the file, which determines the allowed keywords.
    """

    START = auto()
    HEADER = auto()
    TOP_LEVEL = auto()
    TILE = auto()
    STAMP = auto()
    GRID = auto()


def read_hexmap(text: str) -> HexMapDocument:
    """
    Read a hex map file's text into its settings and definitions.

    :param text: The file's contents
    :type text: str
    :returns: The header settings and every definition, in file order
    :rtype: HexMapDocument
    :raises HexMapError: If a line is not well formed
    """
    reader = _HexMapReader()
    for index, line in enumerate(text.splitlines()):
        reader.read_line(line, index + 1)
    reader.finish()
    return reader.document


class _HexMapReader:
    """
    State machine that reads a hex map file one line at a time.

    Instance Variables
    ==================

    :ivar document: Settings and definitions read so far
    :vartype document: HexMapDocument
    :ivar _state: Current position in the file's structure
    :vartype _state: _State
    :ivar _line_number: Number of the line being read
    :vartype _line_number: int
    :ivar _header_seen: Header keywords already read
    :vartype _header_seen: set[str]
    :ivar _root_line: Line number of the root line, if read
    :vartype _root_line: int or None
    :ivar _tile: Tile block being read, if any
    :vartype _tile: TileDefinition or None
    :ivar _stamp: Stamp block being read, if any
    :vartype _stamp: StampDefinition or None
    :ivar _stamp_seen: Stamp keywords already read in the current stamp block
    :vartype _stamp_seen: set[str]
    :ivar _grid_line_count: Number of grid lines the current grid has
    :vartype _grid_line_count: int
    :ivar _codes_per_line: Number of codes on each grid line
    :vartype _codes_per_line: int
    :ivar _grid_lines_read: Number of grid lines read so far
    :vartype _grid_lines_read: int
    """

    def __init__(self) -> None:
        """
        Initialize the reader at the start of a file.
        """
        self.document: HexMapDocument = HexMapDocument(HexMapSettings())
        self._state: _State = _State.START
        self._line_number: int = 0
        self._header_seen: set[str] = set()
        self._root_line: int | None = None
        self._tile: TileDefinition | None = None
        self._stamp: StampDefinition | None = None
        self._stamp_seen: set[str] = set()
        self._grid_line_count: int = 0
        self._codes_per_line: int = 0
        self._grid_lines_read: int = 0

    def read_line(self, line: str, line_number: int) -> None:
        """
        Read one line of the file.

        :param line: The line, without its line break
        :type line: str
        :param line_number: 1-based number of the line
        :type line_number: int
        :raises HexMapError: If the line is not well formed
        """
        self._line_number = line_number

        # Grid lines hold codes, not keywords, and are read by character count
        if self._state is _State.GRID:
            self._read_grid_line(line.split(";", 1)[0])
            return

        tokens = _split_tokens(_strip_comment(line), line_number)
        if not tokens:
            return

        keyword, fields = tokens[0], tokens[1:]
        if self._state is _State.START:
            self._read_first_line(keyword, fields)
        elif self._state in (_State.HEADER, _State.TOP_LEVEL):
            self._read_top_level_line(keyword, fields)
        elif self._state is _State.TILE:
            self._read_tile_line(keyword, fields)
        else:
            self._read_stamp_line(keyword, fields)

    def finish(self) -> None:
        """
        Check the end of the file.

        :raises HexMapError: If the file is empty or a block is not closed
        """
        if self._state is _State.START:
            raise HexMapError("The file is empty; the first line must be hexmap and a version")
        if self._state is _State.HEADER:
            self._finish_header()
        elif self._state is _State.TILE:
            raise HexMapError("Tile block is not closed with end", self._tile.line)
        elif self._state in (_State.STAMP, _State.GRID):
            raise HexMapError("Stamp block is not closed with end", self._stamp.line)

    def _read_first_line(self, keyword: str, fields: list[str]) -> None:
        """
        Read the hexmap line, which must come first.

        :param keyword: The line's keyword
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the line is not hexmap and a supported version
        """
        if keyword != "hexmap" or len(fields) != 1:
            raise HexMapError("The first line must be hexmap and a version", self._line_number)
        if fields[0] != SUPPORTED_VERSION:
            raise HexMapError(f"Unsupported format version {fields[0]}", self._line_number)
        self._state = _State.HEADER

    def _read_top_level_line(self, keyword: str, fields: list[str]) -> None:
        """
        Read a line in the header or between definitions.

        :param keyword: The line's keyword
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the keyword is not allowed here
        """
        if keyword in _HEADER_KEYWORDS:
            if self._state is _State.TOP_LEVEL:
                raise HexMapError("Header lines must come before tile and stamp definitions",
                                  self._line_number)
            self._read_header_line(keyword, fields)
        elif keyword in ("tile", "stamp"):
            if self._state is _State.HEADER:
                self._finish_header()
            if keyword == "tile":
                self._begin_tile(fields)
            else:
                self._begin_stamp(fields)
        else:
            self._reject_keyword(keyword)

    def _read_header_line(self, keyword: str, fields: list[str]) -> None:
        """
        Read one header setting.

        :param keyword: The setting's keyword
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the setting is repeated or its value is invalid
        """
        if keyword in self._header_seen:
            raise HexMapError(f"{keyword} appears more than once", self._line_number)
        self._header_seen.add(keyword)
        if len(fields) != 1:
            raise HexMapError(f"{keyword} takes one value", self._line_number)

        value = fields[0]
        settings = self.document.settings
        if keyword == "root":
            settings.root = value
            self._root_line = self._line_number
        elif keyword == "orientation":
            settings.orientation = self._parse_choice(keyword, value, HexOrientation)
        elif keyword == "offset":
            settings.offset = self._parse_choice(keyword, value, LineOffset)
        else:
            if not _is_whole_number(value):
                raise HexMapError("code_width must be a whole number", self._line_number)
            if int(value) not in SUPPORTED_CODE_WIDTHS:
                raise HexMapError(f"Unsupported code width {value}", self._line_number)
            settings.code_width = int(value)

    def _finish_header(self) -> None:
        """
        Check settings that depend on the whole header, and leave the header.

        The root code is checked here rather than on its own line, because
        code_width may come after it.

        :raises HexMapError: If the root code does not have the required form
        """
        root = self.document.settings.root
        if root is not None:
            self._check_code(root, self._root_line)
        self._state = _State.TOP_LEVEL

    def _begin_tile(self, fields: list[str]) -> None:
        """
        Read a tile line and begin its block.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the code or name is invalid
        """
        code, name = self._parse_code_and_name("tile", fields)
        self._tile = TileDefinition(code, name, self._line_number)
        self.document.tiles.append(self._tile)
        self._state = _State.TILE

    def _begin_stamp(self, fields: list[str]) -> None:
        """
        Read a stamp line and begin its block.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the code or name is invalid
        """
        code, name = self._parse_code_and_name("stamp", fields)
        self._stamp = StampDefinition(code, name, self._line_number)
        self.document.stamps.append(self._stamp)
        self._stamp_seen = set()
        self._state = _State.STAMP

    def _read_tile_line(self, keyword: str, fields: list[str]) -> None:
        """
        Read a line inside a tile block.

        :param keyword: The line's keyword
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the keyword is not allowed in a tile block
        """
        if keyword == "property":
            self._read_property(fields, self._tile.properties)
        elif keyword == "end":
            self._read_end(fields)
            self._tile = None
            self._state = _State.TOP_LEVEL
        else:
            self._reject_keyword(keyword)

    def _read_stamp_line(self, keyword: str, fields: list[str]) -> None:
        """
        Read a line inside a stamp block, outside its grid.

        :param keyword: The line's keyword
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the keyword is not allowed in a stamp block,
                             is repeated, or has invalid values
        """
        stamp = self._stamp
        if keyword in ("size", "origin", "offset", "tiles"):
            if keyword in self._stamp_seen:
                raise HexMapError(f"{keyword} appears more than once in this stamp",
                                  self._line_number)
            self._stamp_seen.add(keyword)

        if keyword == "size":
            width, height = self._parse_pair("size", fields)
            if width < 1 or height < 1:
                raise HexMapError("size values must be at least 1", self._line_number)
            stamp.size = (width, height)
        elif keyword == "origin":
            stamp.origin = self._parse_pair("origin", fields)
            stamp.origin_line = self._line_number
        elif keyword == "offset":
            if len(fields) != 1:
                raise HexMapError("offset takes one value", self._line_number)
            stamp.offset = self._parse_choice("offset", fields[0], LineOffset)
        elif keyword == "flag":
            self._read_flag(fields)
        elif keyword == "property":
            self._read_property(fields, stamp.properties)
        elif keyword == "tiles":
            self._begin_grid(fields)
        elif keyword == "end":
            self._end_stamp(fields)
        else:
            self._reject_keyword(keyword)

    def _read_flag(self, fields: list[str]) -> None:
        """
        Read a flag line. Writing a flag more than once has no further effect.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the flag is unknown
        """
        if len(fields) != 1:
            raise HexMapError("flag takes one name", self._line_number)
        name = fields[0]
        if name not in KNOWN_FLAGS:
            raise HexMapError(f"Unknown flag {name}", self._line_number)
        self._stamp.flags.add(name)

    def _begin_grid(self, fields: list[str]) -> None:
        """
        Read a tiles line and begin reading the grid.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the stamp's size has not been read
        """
        if fields:
            raise HexMapError("tiles takes no values", self._line_number)
        if self._stamp.size is None:
            raise HexMapError("tiles must come after size", self._line_number)

        # Each grid line is a straight line of hexes: a row for pointy-top
        # grids and a column for flat-top grids
        width, height = self._stamp.size
        if self.document.settings.orientation is HexOrientation.POINTY:
            self._grid_line_count, self._codes_per_line = height, width
        else:
            self._grid_line_count, self._codes_per_line = width, height
        self._grid_lines_read = 0
        self._stamp.has_grid = True
        self._state = _State.GRID

    def _read_grid_line(self, content: str) -> None:
        """
        Read one grid line, or the end line that follows the grid.

        :param content: The line, without its comment
        :type content: str
        :raises HexMapError: If the line has the wrong length or an invalid
                             code, or the grid is not followed by end
        """
        characters = "".join(content.split())
        if not characters:
            return

        if self._grid_lines_read == self._grid_line_count:
            if content.split() != ["end"]:
                raise HexMapError(f"Expected end after {self._grid_line_count} grid lines",
                                  self._line_number)
            self._state = _State.STAMP
            return

        # Every code, including null, is exactly code_width characters, so the
        # line's length without whitespace is known in advance
        code_width = self.document.settings.code_width
        expected_length = self._codes_per_line * code_width
        if len(characters) != expected_length:
            raise HexMapError(
                f"Grid line has {len(characters)} characters, but {self._codes_per_line} "
                f"codes of width {code_width} need {expected_length}",
                self._line_number,
            )

        for index in range(self._codes_per_line):
            chunk = characters[index * code_width:(index + 1) * code_width]
            if set(chunk) == {"-"}:
                code = None
            elif set(chunk) <= _CODE_CHARACTERS:
                code = chunk
            else:
                raise HexMapError(f"{chunk!r} is not a valid code or null", self._line_number)

            # A line's position along the grid is its row for pointy-top grids
            # and its column for flat-top grids
            if self.document.settings.orientation is HexOrientation.POINTY:
                position = (index, self._grid_lines_read)
            else:
                position = (self._grid_lines_read, index)
            self._stamp.grid[position] = code
            self._stamp.cell_lines[position] = self._line_number

        self._grid_lines_read += 1

    def _end_stamp(self, fields: list[str]) -> None:
        """
        Read the end line that closes a stamp block.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the stamp has no size or no grid
        """
        self._read_end(fields)
        stamp = self._stamp
        if stamp.size is None:
            raise HexMapError(f"Stamp {stamp.code} has no size", stamp.line)
        if not stamp.has_grid:
            raise HexMapError(f"Stamp {stamp.code} has no grid", stamp.line)
        if stamp.offset is None:
            stamp.offset = self.document.settings.offset
        self._stamp = None
        self._state = _State.TOP_LEVEL

    def _read_end(self, fields: list[str]) -> None:
        """
        Check an end line.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :raises HexMapError: If the line has fields
        """
        if fields:
            raise HexMapError("end takes no values", self._line_number)

    def _read_property(self, fields: list[str], properties: dict[str, str]) -> None:
        """
        Read a property line into a block's properties.

        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :param properties: The block's properties, which receive the new one
        :type properties: dict[str, str]
        :raises HexMapError: If the property is malformed or already set
        """
        if len(fields) != 1:
            raise HexMapError("property takes one name=value", self._line_number)
        token = fields[0]
        if "=" not in token:
            raise HexMapError("Property has no =", self._line_number)

        name, value = token.split("=", 1)
        self._check_name(name)
        if name in properties:
            raise HexMapError(f"Property {name} is set more than once", self._line_number)
        if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
            value = _unescape(value[1:-1])
        properties[name] = value

    def _parse_code_and_name(self, keyword: str, fields: list[str]) -> tuple[str, str]:
        """
        Read the code and name fields of a tile or stamp line.

        :param keyword: The line's keyword, for errors
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :returns: (code, name)
        :rtype: tuple[str, str]
        :raises HexMapError: If there are not two fields, or either is invalid
        """
        if len(fields) != 2:
            raise HexMapError(f"{keyword} takes a code and a name", self._line_number)
        code, name = fields
        self._check_code(code, self._line_number)
        self._check_name(name)
        return code, name

    def _parse_pair(self, keyword: str, fields: list[str]) -> tuple[int, int]:
        """
        Read two whole-number fields.

        :param keyword: The line's keyword, for errors
        :type keyword: str
        :param fields: The line's fields after the keyword
        :type fields: list[str]
        :returns: The two numbers
        :rtype: tuple[int, int]
        :raises HexMapError: If there are not exactly two whole numbers
        """
        if len(fields) != 2 or not all(_is_whole_number(value) for value in fields):
            raise HexMapError(f"{keyword} takes two whole numbers", self._line_number)
        return int(fields[0]), int(fields[1])

    def _parse_choice(self, keyword: str, value: str, choices: type[Enum]) -> Enum:
        """
        Read a value that must be one of an enum's values.

        :param keyword: The line's keyword, for errors
        :type keyword: str
        :param value: The value to read
        :type value: str
        :param choices: Enum whose values are the allowed choices
        :type choices: type[Enum]
        :returns: The matching enum member
        :rtype: Enum
        :raises HexMapError: If the value matches no choice
        """
        for choice in choices:
            if choice.value == value:
                return choice
        allowed = " or ".join(choice.value for choice in choices)
        raise HexMapError(f"{keyword} must be {allowed}", self._line_number)

    def _check_code(self, code: str, line: int | None) -> None:
        """
        Check that a code has the form the header's code width requires.

        :param code: The code
        :type code: str
        :param line: Line number to report if the code is invalid
        :type line: int or None
        :raises HexMapError: If the code has the wrong length or characters
        """
        width = self.document.settings.code_width
        if len(code) != width or not set(code) <= _CODE_CHARACTERS:
            raise HexMapError(f"Code {code!r} must be exactly {width} ASCII letters or digits",
                              line)

    def _check_name(self, name: str) -> None:
        """
        Check that a name uses only the allowed characters.

        :param name: The name
        :type name: str
        :raises HexMapError: If the name is empty or has other characters
        """
        if not name or not set(name) <= _NAME_CHARACTERS:
            raise HexMapError(
                f"Name {name!r} may contain only ASCII letters, digits, hyphens, and underscores",
                self._line_number,
            )

    def _reject_keyword(self, keyword: str) -> None:
        """
        Report a keyword that is unknown or not allowed where it appears.

        :param keyword: The keyword
        :type keyword: str
        :raises HexMapError: Always
        """
        if keyword in _KNOWN_KEYWORDS:
            raise HexMapError(f"{keyword} is not allowed here", self._line_number)
        raise HexMapError(f"Unknown keyword {keyword}", self._line_number)


def _strip_comment(line: str) -> str:
    """
    Remove a comment: the first semicolon outside a quoted value, and
    everything after it.

    :param line: The line
    :type line: str
    :returns: The line without its comment
    :rtype: str
    """
    in_quote = False
    escaped = False
    for index, character in enumerate(line):
        if in_quote:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_quote = False
        elif character == '"':
            in_quote = True
        elif character == ";":
            return line[:index]
    return line


def _split_tokens(content: str, line_number: int) -> list[str]:
    """
    Split a line into tokens on whitespace outside quoted values.

    Quotes stay in the tokens; property reading removes them.

    :param content: The line, without its comment
    :type content: str
    :param line_number: 1-based number of the line, for errors
    :type line_number: int
    :returns: The tokens
    :rtype: list[str]
    :raises HexMapError: If a quoted value is not closed
    """
    tokens = []
    current = []
    in_quote = False
    escaped = False
    for character in content:
        if in_quote:
            current.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_quote = False
        elif character.isspace():
            if current:
                tokens.append("".join(current))
                current = []
        else:
            current.append(character)
            if character == '"':
                in_quote = True

    if in_quote:
        raise HexMapError("A quoted value is not closed", line_number)
    if current:
        tokens.append("".join(current))
    return tokens


def _unescape(value: str) -> str:
    """
    Replace the escapes allowed in quoted values: \\" and \\\\.

    :param value: A quoted value, without its surrounding quotes
    :type value: str
    :returns: The value with escapes replaced
    :rtype: str
    """
    result = []
    index = 0
    while index < len(value):
        character = value[index]
        if character == "\\" and index + 1 < len(value) and value[index + 1] in ('"', "\\"):
            result.append(value[index + 1])
            index += 2
        else:
            result.append(character)
            index += 1
    return "".join(result)


def _is_whole_number(value: str) -> bool:
    """
    Check whether a field is a whole number, optionally negative.

    :param value: The field
    :type value: str
    :returns: True if the field is a whole number
    :rtype: bool
    """
    digits = value[1:] if value.startswith("-") else value
    return digits.isascii() and digits.isdigit()
