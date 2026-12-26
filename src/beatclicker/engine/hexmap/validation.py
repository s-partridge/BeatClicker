"""
Validation of hex map definitions after reading.

Follows the "After Reading" and "Cycles and Depth" parts of the Validation
section of docs/map-loading.md. Rules about individual lines are checked by
the reader; this module checks how definitions relate to each other.

Functions:
    validate_hexmap: Check a read document and index its definitions by code
"""

from __future__ import annotations

from beatclicker.engine.hexmap.definitions import (
    HexMapDocument,
    StampDefinition,
    TileDefinition,
)
from beatclicker.engine.hexmap.errors import HexMapError

# Deepest allowed stamp nesting. A stamp that places no stamps has depth 1.
MAX_DEPTH = 8

# A tile or stamp definition
Definition = TileDefinition | StampDefinition


def validate_hexmap(document: HexMapDocument) -> dict[str, Definition]:
    """
    Check how a read document's definitions relate to each other.

    After this succeeds, every code is unique and defined, the root is a
    stamp, every origin is valid, no stamp contains itself, and no stamp is
    nested more than MAX_DEPTH levels deep.

    :param document: A document produced by the reader
    :type document: HexMapDocument
    :returns: Every definition, by code
    :rtype: dict[str, TileDefinition or StampDefinition]
    :raises HexMapError: If any rule is broken. The loader stops at the first.
    """
    definitions = _index_by_code(document)
    _check_names(document)
    _check_root(document, definitions)
    for stamp in document.stamps:
        _check_grid_codes(stamp, definitions)
        _check_origin(stamp)
    children = _get_stamp_children(document, definitions)
    _check_cycles(document, children)
    _check_depth(document, children)
    return definitions


def _get_definitions_in_file_order(document: HexMapDocument) -> list[Definition]:
    """
    Get every tile and stamp definition, ordered by the line it begins on.

    :param document: The document
    :type document: HexMapDocument
    :returns: All definitions in file order
    :rtype: list[TileDefinition or StampDefinition]
    """
    definitions: list[Definition] = [*document.tiles, *document.stamps]
    definitions.sort(key=_get_line)
    return definitions


def _get_line(definition: Definition) -> int:
    """
    Get the line a definition begins on, for sorting.

    :param definition: The definition
    :type definition: TileDefinition or StampDefinition
    :returns: Its line number
    :rtype: int
    """
    return definition.line


def _index_by_code(document: HexMapDocument) -> dict[str, Definition]:
    """
    Index definitions by code, checking that no two share one.

    :param document: The document
    :type document: HexMapDocument
    :returns: Every definition, by code
    :rtype: dict[str, TileDefinition or StampDefinition]
    :raises HexMapError: If a code is used twice, at the later definition
    """
    definitions: dict[str, Definition] = {}
    for definition in _get_definitions_in_file_order(document):
        earlier = definitions.get(definition.code)
        if earlier is not None:
            raise HexMapError(f"Code {definition.code!r} is already used on line {earlier.line}",
                              definition.line)
        definitions[definition.code] = definition
    return definitions


def _check_names(document: HexMapDocument) -> None:
    """
    Check that no two definitions share a name.

    :param document: The document
    :type document: HexMapDocument
    :raises HexMapError: If a name is used twice, at the later definition
    """
    seen: dict[str, Definition] = {}
    for definition in _get_definitions_in_file_order(document):
        earlier = seen.get(definition.name)
        if earlier is not None:
            raise HexMapError(f"Name {definition.name!r} is already used on line {earlier.line}",
                              definition.line)
        seen[definition.name] = definition


def _check_root(document: HexMapDocument, definitions: dict[str, Definition]) -> None:
    """
    Check that the header names a root, and that the root is a stamp.

    :param document: The document
    :type document: HexMapDocument
    :param definitions: Every definition, by code
    :type definitions: dict[str, TileDefinition or StampDefinition]
    :raises HexMapError: If the root line is missing, or its code is not a stamp's
    """
    settings = document.settings
    if settings.root is None:
        raise HexMapError("The header has no root line")
    if not isinstance(definitions.get(settings.root), StampDefinition):
        raise HexMapError(f"Root {settings.root!r} is not the code of a stamp",
                          settings.root_line)


def _check_grid_codes(stamp: StampDefinition, definitions: dict[str, Definition]) -> None:
    """
    Check that every code in a stamp's grid is defined.

    :param stamp: The stamp
    :type stamp: StampDefinition
    :param definitions: Every definition, by code
    :type definitions: dict[str, TileDefinition or StampDefinition]
    :raises HexMapError: At the first undefined code, in file order
    """
    for position in _get_positions_in_file_order(stamp):
        code = stamp.grid[position]
        if code is not None and code not in definitions:
            raise HexMapError(f"Code {code!r} is not defined", stamp.cell_lines[position])


def _check_origin(stamp: StampDefinition) -> None:
    """
    Check that a stamp's origin lies inside its grid and not on a null cell.

    :param stamp: The stamp
    :type stamp: StampDefinition
    :raises HexMapError: If the origin is outside the grid or on a null cell
    """
    col, row = stamp.get_origin()
    width, height = stamp.size
    if stamp.origin is not None:
        if not (0 <= col < width and 0 <= row < height):
            raise HexMapError("The origin is outside the grid", stamp.origin_line)
        if stamp.grid[(col, row)] is None:
            raise HexMapError("The origin is on a null cell", stamp.origin_line)
    elif stamp.grid[(col, row)] is None:
        raise HexMapError(f"Stamp {stamp.code}'s center cell is null, so it needs an origin line",
                          stamp.line)


def _get_positions_in_file_order(stamp: StampDefinition) -> list[tuple[int, int]]:
    """
    Get a stamp's grid positions in the order their codes appear in the file.

    :param stamp: The stamp
    :type stamp: StampDefinition
    :returns: Grid positions, in file order
    :rtype: list[tuple[int, int]]
    """
    # Grids are stored by (col, row), but read line by line. Each cell
    # remembers its line, and cells on the same line were read in order of
    # their position along it.
    positions = list(stamp.grid)
    positions.sort(key=stamp.cell_lines.__getitem__)
    return positions


def _get_stamp_children(document: HexMapDocument,
                        definitions: dict[str, Definition]) -> dict[str, list[str]]:
    """
    Get, for each stamp, the codes of the stamps placed in its grid.

    :param document: The document
    :type document: HexMapDocument
    :param definitions: Every definition, by code
    :type definitions: dict[str, TileDefinition or StampDefinition]
    :returns: Each stamp's code, mapped to the distinct stamp codes in its
              grid, in file order
    :rtype: dict[str, list[str]]
    """
    children: dict[str, list[str]] = {}
    for stamp in document.stamps:
        placed: list[str] = []
        for position in _get_positions_in_file_order(stamp):
            code = stamp.grid[position]
            if isinstance(definitions.get(code), StampDefinition) and code not in placed:
                placed.append(code)
        children[stamp.code] = placed
    return children


def _check_cycles(document: HexMapDocument, children: dict[str, list[str]]) -> None:
    """
    Check that no stamp contains itself, directly or through other stamps.

    Every stamp is checked, whether or not it is ever placed.

    :param document: The document
    :type document: HexMapDocument
    :param children: Each stamp's code, mapped to the stamp codes in its grid
    :type children: dict[str, list[str]]
    :raises HexMapError: Naming the chain of stamps that forms the cycle
    """
    stamps = {stamp.code: stamp for stamp in document.stamps}
    finished: set[str] = set()

    for start in stamps:
        if start in finished:
            continue

        # Depth-first walk with an explicit stack, so long chains cannot
        # exceed Python's recursion limit. Each entry is a stamp code and the
        # index of the next child to visit.
        path: list[str] = [start]
        stack: list[tuple[str, int]] = [(start, 0)]
        while stack:
            code, index = stack[-1]
            if index == len(children[code]):
                stack.pop()
                path.pop()
                finished.add(code)
                continue

            stack[-1] = (code, index + 1)
            child = children[code][index]
            if child in path:
                chain = path[path.index(child):] + [child]
                names = " → ".join(stamps[link].name for link in chain)
                raise HexMapError(f"Stamps contain themselves: {names}", stamps[child].line)
            if child not in finished:
                path.append(child)
                stack.append((child, 0))


def _check_depth(document: HexMapDocument, children: dict[str, list[str]]) -> None:
    """
    Check that no stamp is nested more than MAX_DEPTH levels deep.

    Every stamp is checked, whether or not it is ever placed. Must run after
    _check_cycles.

    :param document: The document
    :type document: HexMapDocument
    :param children: Each stamp's code, mapped to the stamp codes in its grid
    :type children: dict[str, list[str]]
    :raises HexMapError: At the first stamp found to be too deep
    """
    stamps = {stamp.code: stamp for stamp in document.stamps}
    depths: dict[str, int] = {}
    for stamp in document.stamps:
        _get_depth(stamp.code, stamp.code, 1, stamps, children, depths)


def _get_depth(code: str, start: str, level: int, stamps: dict[str, StampDefinition],
               children: dict[str, list[str]], depths: dict[str, int]) -> int:
    """
    Get a stamp's depth: 1 if it places no stamps, otherwise one more than
    the deepest stamp it places.

    :param code: The stamp's code
    :type code: str
    :param start: Code of the stamp where this walk began, for errors
    :type start: str
    :param level: How many stamps deep this call is from where the walk
                  began, including this one
    :type level: int
    :param stamps: Every stamp, by code
    :type stamps: dict[str, StampDefinition]
    :param children: Each stamp's code, mapped to the stamp codes in its grid
    :type children: dict[str, list[str]]
    :param depths: Depths already computed, by code, which this fills in
    :type depths: dict[str, int]
    :returns: The stamp's depth
    :rtype: int
    :raises HexMapError: If the stamp, or one placed in it, is too deep
    """
    if code in depths:
        return depths[code]

    # A chain longer than MAX_DEPTH below the starting stamp already makes
    # the starting stamp too deep, so stopping here reports it and keeps
    # recursion shallow
    if level > MAX_DEPTH:
        raise HexMapError(f"Stamp {start} is nested more than {MAX_DEPTH} levels deep",
                          stamps[start].line)

    deepest = 0
    for child in children[code]:
        deepest = max(deepest, _get_depth(child, start, level + 1, stamps, children, depths))
    depth = deepest + 1
    if depth > MAX_DEPTH:
        raise HexMapError(f"Stamp {code} is nested more than {MAX_DEPTH} levels deep",
                          stamps[code].line)
    depths[code] = depth
    return depth
