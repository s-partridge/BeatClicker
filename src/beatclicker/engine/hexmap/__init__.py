"""
Hex map file loading.

Loads hex map files as defined in docs/map-format.md, following the procedure
in docs/map-loading.md. Pure functions and data, with no engine lifecycle.

Most callers need only load_hexmap or load_hexmap_file. The stages they run,
read_hexmap, validate_hexmap, and build_hexmap, are also available.

Classes:
    HexMap: Everything a successful load produces
    BoardHex: One hex of the board
    MapObject: One object on the board
    HexMapError: Raised when a hex map file is invalid
    HexMapDocument: Everything read from a file
    HexMapSettings: File-wide settings from the header
    TileDefinition: A tile definition
    StampDefinition: A stamp definition
    LineOffset: Which line of a grid is shifted by half a hex

Functions:
    load_hexmap: Load a hex map from its text
    load_hexmap_file: Load a hex map from a UTF-8 file
    read_hexmap: Read a hex map file's text into a HexMapDocument
    validate_hexmap: Check a read document and index its definitions by code
    build_hexmap: Build a validated document into a HexMap
    parse_color: Convert a color property value to an RGB tuple
    parse_image_width: Convert an image_width property value to a number
"""

from beatclicker.engine.hexmap.builder import build_hexmap
from beatclicker.engine.hexmap.definitions import (
    HexMapDocument,
    HexMapSettings,
    LineOffset,
    StampDefinition,
    TileDefinition,
)
from beatclicker.engine.hexmap.errors import HexMapError
from beatclicker.engine.hexmap.hexmap import BoardHex, HexMap, MapObject
from beatclicker.engine.hexmap.loader import load_hexmap, load_hexmap_file
from beatclicker.engine.hexmap.properties import parse_color, parse_image_width
from beatclicker.engine.hexmap.reader import read_hexmap
from beatclicker.engine.hexmap.validation import validate_hexmap

__all__ = [
    "BoardHex",
    "HexMap",
    "HexMapDocument",
    "HexMapError",
    "HexMapSettings",
    "LineOffset",
    "MapObject",
    "StampDefinition",
    "TileDefinition",
    "build_hexmap",
    "load_hexmap",
    "load_hexmap_file",
    "parse_color",
    "parse_image_width",
    "read_hexmap",
    "validate_hexmap",
]
