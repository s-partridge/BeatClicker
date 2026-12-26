"""
Building validated hex map definitions into a board.

Follows the "Building a Stamp", "Positioning", "Objects", and "Output"
sections of docs/map-loading.md.

Functions:
    build_hexmap: Build a validated document into a HexMap
"""

from __future__ import annotations

from dataclasses import dataclass, field

from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.offset import OffsetConvention
from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.hexmap.definitions import (
    GridPosition,
    HexMapDocument,
    StampDefinition,
    TileDefinition,
)
from beatclicker.engine.hexmap.hexmap import BoardHex, HexMap, MapObject

# A tile or stamp definition
Definition = TileDefinition | StampDefinition


@dataclass
class _Cell:
    """
    One cell of a built stamp.

    :ivar tile: The tile on this cell
    :vartype tile: TileDefinition
    :ivar memberships: Numbers of the objects this cell belongs to
    :vartype memberships: set[int]
    """

    tile: TileDefinition
    memberships: set[int] = field(default_factory=set)


@dataclass
class _PendingObject:
    """
    An object created while building, with its position in the coordinates of
    the stamp currently being built.

    :ivar number: The object's number
    :vartype number: int
    :ivar stamp: The stamp the object was built from
    :vartype stamp: StampDefinition
    :ivar position: Where its origin lies
    :vartype position: tuple[int, int]
    """

    number: int
    stamp: StampDefinition
    position: GridPosition


@dataclass
class _BuiltStamp:
    """
    A stamp built into cells, in its own grid coordinates.

    :ivar cells: Each cell, by position
    :vartype cells: dict[tuple[int, int], _Cell]
    :ivar objects: Objects created within the stamp, including its own
    :vartype objects: list[_PendingObject]
    """

    cells: dict[GridPosition, _Cell] = field(default_factory=dict)
    objects: list[_PendingObject] = field(default_factory=list)


def build_hexmap(document: HexMapDocument, definitions: dict[str, Definition]) -> HexMap:
    """
    Build a validated document into a board.

    :param document: A document produced by the reader
    :type document: HexMapDocument
    :param definitions: Every definition, by code, as returned by validation
    :type definitions: dict[str, TileDefinition or StampDefinition]
    :returns: The loaded map
    :rtype: HexMap
    """
    root = definitions[document.settings.root]
    built = _StampBuilder(definitions, document.settings.orientation).build(root)

    board: dict[GridPosition, BoardHex] = {}
    hexes_by_object: dict[int, list[GridPosition]] = {}
    for position in sorted(built.cells, key=_get_row_then_column):
        cell = built.cells[position]
        board[position] = BoardHex(cell.tile, tuple(sorted(cell.memberships)))
        for number in cell.memberships:
            hexes_by_object.setdefault(number, []).append(position)

    # Objects whose every hex was clipped away have no presence on the board
    # and are dropped. Positions were added in sorted order, so each object's
    # hexes are already sorted by row, then by column.
    objects = [
        MapObject(pending.number, pending.stamp, pending.position,
                  tuple(hexes_by_object[pending.number]))
        for pending in sorted(built.objects, key=_get_number)
        if pending.number in hexes_by_object
    ]

    return HexMap(
        orientation=document.settings.orientation,
        offset=root.offset,
        tiles={tile.code: tile for tile in document.tiles},
        stamps={stamp.code: stamp for stamp in document.stamps},
        board=board,
        objects=objects,
    )


class _StampBuilder:
    """
    Builds stamps into cells, numbering objects as they are created.

    Instance Variables
    ==================

    :ivar _definitions: Every definition, by code
    :vartype _definitions: dict[str, TileDefinition or StampDefinition]
    :ivar _orientation: Orientation of every hex in the file
    :vartype _orientation: HexOrientation
    :ivar _next_number: Number the next object created will receive
    :vartype _next_number: int
    """

    def __init__(self, definitions: dict[str, Definition], orientation: HexOrientation) -> None:
        """
        Initialize the builder.

        :param definitions: Every definition, by code
        :type definitions: dict[str, TileDefinition or StampDefinition]
        :param orientation: Orientation of every hex in the file
        :type orientation: HexOrientation
        """
        self._definitions: dict[str, Definition] = definitions
        self._orientation: HexOrientation = orientation
        self._next_number: int = 0

    def build(self, stamp: StampDefinition) -> _BuiltStamp:
        """
        Build a stamp, and every stamp placed in it, into cells.

        Validation guarantees the recursion ends and is at most MAX_DEPTH deep.

        :param stamp: The stamp to build
        :type stamp: StampDefinition
        :returns: The stamp's cells and the objects created within it, in the
                  stamp's own grid coordinates
        :rtype: _BuiltStamp
        """
        built = _BuiltStamp()
        positions = stamp.get_positions_in_file_order()

        # 1. Base: every tile code in the grid becomes a cell
        for position in positions:
            definition = self._get_definition(stamp.grid[position])
            if isinstance(definition, TileDefinition):
                built.cells[position] = _Cell(definition)

        # 2. Placements: every stamp code places that stamp, in file order
        for position in positions:
            definition = self._get_definition(stamp.grid[position])
            if isinstance(definition, StampDefinition):
                placed = self.build(definition)
                self._place(placed, definition, position, stamp, built)

        # 3. Clip to the stamp's shape, its non-null grid positions
        if "noclip" not in stamp.flags:
            built.cells = {position: cell for position, cell in built.cells.items()
                           if stamp.grid.get(position) is not None}

        # 4. Objects: this placement of an object stamp is one object
        if "object" in stamp.flags:
            number = self._next_number
            self._next_number += 1
            for cell in built.cells.values():
                cell.memberships.add(number)
            built.objects.append(_PendingObject(number, stamp, stamp.get_origin()))

        return built

    def _get_definition(self, code: str | None) -> Definition | None:
        """
        Look up the definition for a grid code.

        :param code: A code, or None for null
        :type code: str or None
        :returns: The definition, or None for null
        :rtype: TileDefinition or StampDefinition or None
        """
        return None if code is None else self._definitions[code]

    def _place(self, placed: _BuiltStamp, placed_stamp: StampDefinition, target: GridPosition,
               parent_stamp: StampDefinition, parent: _BuiltStamp) -> None:
        """
        Position a built stamp so its origin lies on a target cell, and write
        it into the stamp it is placed in.

        :param placed: The built stamp being placed
        :type placed: _BuiltStamp
        :param placed_stamp: Its definition
        :type placed_stamp: StampDefinition
        :param target: The cell holding its code, in the parent's coordinates
        :type target: tuple[int, int]
        :param parent_stamp: Definition of the stamp it is placed in
        :type parent_stamp: StampDefinition
        :param parent: The stamp it is placed in, being built
        :type parent: _BuiltStamp
        """
        placement = _Placement(
            placed_stamp.offset.to_convention(self._orientation),
            parent_stamp.offset.to_convention(self._orientation),
            placed_stamp.get_origin(),
            target,
        )

        # A later write replaces the tile, but memberships only accumulate
        for position, cell in placed.cells.items():
            moved = placement.move(position)
            existing = parent.cells.get(moved)
            if existing is None:
                parent.cells[moved] = _Cell(cell.tile, set(cell.memberships))
            else:
                existing.tile = cell.tile
                existing.memberships |= cell.memberships

        for pending in placed.objects:
            parent.objects.append(_PendingObject(pending.number, pending.stamp,
                                                 placement.move(pending.position)))


class _Placement:
    """
    Converts positions in a placed stamp's grid to positions in the grid it is
    placed in, keeping the stamp's shape.

    Offset coordinates cannot be added directly, because alternate lines are
    shifted. Positions are converted to axial coordinates, offset from the
    origin, moved to the target, and converted back.

    Instance Variables
    ==================

    :ivar _placed: Offset convention of the placed stamp's grid
    :vartype _placed: OffsetConvention
    :ivar _parent: Offset convention of the grid it is placed in
    :vartype _parent: OffsetConvention
    :ivar _origin: The placed stamp's origin, in axial coordinates
    :vartype _origin: HexCoord
    :ivar _target: The target cell, in axial coordinates
    :vartype _target: HexCoord
    """

    def __init__(self, placed: OffsetConvention, parent: OffsetConvention,
                 origin: GridPosition, target: GridPosition) -> None:
        """
        Initialize the placement.

        :param placed: Offset convention of the placed stamp's grid
        :type placed: OffsetConvention
        :param parent: Offset convention of the grid it is placed in
        :type parent: OffsetConvention
        :param origin: The placed stamp's origin, in its own grid
        :type origin: tuple[int, int]
        :param target: The cell its origin lands on, in the parent's grid
        :type target: tuple[int, int]
        """
        self._placed: OffsetConvention = placed
        self._parent: OffsetConvention = parent
        self._origin: HexCoord = placed.to_axial(*origin)
        self._target: HexCoord = parent.to_axial(*target)

    def move(self, position: GridPosition) -> GridPosition:
        """
        Convert a position in the placed stamp's grid to the parent's grid.

        :param position: Position in the placed stamp's grid
        :type position: tuple[int, int]
        :returns: The same cell's position in the parent's grid
        :rtype: tuple[int, int]
        """
        offset_from_origin = self._placed.to_axial(*position) - self._origin
        return self._parent.from_axial(self._target + offset_from_origin)


def _get_row_then_column(position: GridPosition) -> tuple[int, int]:
    """
    Get a sort key that orders positions by row, then by column.

    :param position: A position as (col, row)
    :type position: tuple[int, int]
    :returns: (row, col)
    :rtype: tuple[int, int]
    """
    return position[1], position[0]


def _get_number(pending: _PendingObject) -> int:
    """
    Get an object's number, for sorting.

    :param pending: The object
    :type pending: _PendingObject
    :returns: Its number
    :rtype: int
    """
    return pending.number
