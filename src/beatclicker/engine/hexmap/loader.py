"""
Loading hex map files.

Runs the stages of docs/map-loading.md in order: read, validate, build.

Functions:
    load_hexmap: Load a hex map from its text
    load_hexmap_file: Load a hex map from a UTF-8 file
"""

from __future__ import annotations

from pathlib import Path

from beatclicker.engine.hexmap.builder import build_hexmap
from beatclicker.engine.hexmap.errors import HexMapError
from beatclicker.engine.hexmap.hexmap import HexMap
from beatclicker.engine.hexmap.reader import read_hexmap
from beatclicker.engine.hexmap.validation import validate_hexmap


def load_hexmap(text: str) -> HexMap:
    """
    Load a hex map from its text.

    :param text: The file's contents
    :type text: str
    :returns: The loaded map
    :rtype: HexMap
    :raises HexMapError: If the file is invalid
    """
    document = read_hexmap(text)
    definitions = validate_hexmap(document)
    return build_hexmap(document, definitions)


def load_hexmap_file(path: str | Path) -> HexMap:
    """
    Load a hex map from a file, which must be UTF-8 text.

    :param path: Path to the file
    :type path: str or Path
    :returns: The loaded map
    :rtype: HexMap
    :raises HexMapError: If the file is not valid UTF-8, or is invalid
    :raises OSError: If the file cannot be read
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise HexMapError(f"The file is not valid UTF-8: {error}") from error
    return load_hexmap(text)
