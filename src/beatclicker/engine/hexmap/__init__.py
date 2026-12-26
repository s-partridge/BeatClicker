"""
Hex map file loading.

Loads hex map files as defined in docs/map-format.md, following the procedure
in docs/map-loading.md. Pure functions and data, with no engine lifecycle.

Classes:
    HexMapError: Raised when a hex map file is invalid
    HexMapDocument: Everything read from a file
    HexMapSettings: File-wide settings from the header
    TileDefinition: A tile definition
    StampDefinition: A stamp definition
    LineOffset: Which line of a grid is shifted by half a hex

Functions:
    read_hexmap: Read a hex map file's text into a HexMapDocument
    validate_hexmap: Check a read document and index its definitions by code
"""

from beatclicker.engine.hexmap.definitions import (
    HexMapDocument,
    HexMapSettings,
    LineOffset,
    StampDefinition,
    TileDefinition,
)
from beatclicker.engine.hexmap.errors import HexMapError
from beatclicker.engine.hexmap.reader import read_hexmap
from beatclicker.engine.hexmap.validation import validate_hexmap

__all__ = [
    "HexMapDocument",
    "HexMapError",
    "HexMapSettings",
    "LineOffset",
    "StampDefinition",
    "TileDefinition",
    "read_hexmap",
    "validate_hexmap",
]
