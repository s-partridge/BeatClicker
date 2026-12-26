"""
The result of loading a hex map file.

Matches the Output section of docs/map-loading.md.

Classes:
    BoardHex: One hex of the board
    MapObject: One object on the board
    HexMap: Everything a successful load produces
"""

from __future__ import annotations

from dataclasses import dataclass

from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.hexmap.definitions import (
    GridPosition,
    LineOffset,
    StampDefinition,
    TileDefinition,
)


@dataclass(frozen=True)
class BoardHex:
    """
    One hex of the board.

    :ivar tile: The tile on this hex
    :vartype tile: TileDefinition
    :ivar objects: Numbers of the objects this hex belongs to, in ascending
                   order. Empty if it belongs to none.
    :vartype objects: tuple[int, ...]
    """

    tile: TileDefinition
    objects: tuple[int, ...]


@dataclass(frozen=True)
class MapObject:
    """
    One object on the board: one placement of a stamp with the object flag.

    :ivar number: Unique within the load, assigned in the order objects were
                  created
    :vartype number: int
    :ivar stamp: The stamp the object was built from
    :vartype stamp: StampDefinition
    :ivar position: Where the object's origin lies, in the root's grid
                    coordinates
    :vartype position: tuple[int, int]
    :ivar hexes: Board positions that belong to the object, sorted by row,
                 then by column
    :vartype hexes: tuple[tuple[int, int], ...]
    """

    number: int
    stamp: StampDefinition
    position: GridPosition
    hexes: tuple[GridPosition, ...]


@dataclass(frozen=True)
class HexMap:
    """
    Everything a successful load produces.

    Board positions are offset coordinates in the root's grid. Interpret them
    with orientation and offset.

    :ivar orientation: Orientation of every hex in the file
    :vartype orientation: HexOrientation
    :ivar offset: The root's offset
    :vartype offset: LineOffset
    :ivar tiles: Every tile definition, by code, in file order
    :vartype tiles: dict[str, TileDefinition]
    :ivar stamps: Every stamp definition, by code, in file order
    :vartype stamps: dict[str, StampDefinition]
    :ivar board: Each hex, by position, sorted by row, then by column
    :vartype board: dict[tuple[int, int], BoardHex]
    :ivar objects: Each object with at least one hex, by ascending number
    :vartype objects: list[MapObject]
    """

    orientation: HexOrientation
    offset: LineOffset
    tiles: dict[str, TileDefinition]
    stamps: dict[str, StampDefinition]
    board: dict[GridPosition, BoardHex]
    objects: list[MapObject]
