"""
Definitions read from a hex map file.

These types hold a file's contents as read, before validation and building.
See docs/map-format.md for what each part means.

Classes:
    LineOffset: Which line of a grid is shifted by half a hex
    HexMapSettings: File-wide settings from the header
    TileDefinition: A tile definition
    StampDefinition: A stamp definition
    HexMapDocument: Everything read from a file
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from beatclicker.engine.hex.offset import OffsetConvention
from beatclicker.engine.hex.orientation import HexOrientation

# A position in a grid's offset coordinates: (col, row)
GridPosition = tuple[int, int]


class LineOffset(Enum):
    """
    Which line of a grid is shifted by half a hex: the grid's own first line
    or its second line. Lines alternate from there.
    """

    FIRST = "first"
    SECOND = "second"

    def to_convention(self, orientation: HexOrientation) -> OffsetConvention:
        """
        Get the offset convention for a grid with this offset.

        Lines are zero-indexed, so the second line is line 1. A grid whose
        second line is shifted has its odd-numbered lines shifted.

        :param orientation: Orientation of the grid
        :type orientation: HexOrientation
        :returns: The equivalent offset convention
        :rtype: OffsetConvention
        """
        return OffsetConvention(orientation, odd_lines_shifted=self is LineOffset.SECOND)


@dataclass
class HexMapSettings:
    """
    File-wide settings from a hex map file's header.

    :ivar root: Code of the root stamp, or None if the header had no root line
    :vartype root: str or None
    :ivar root_line: Line number of the root line, or None if there was none
    :vartype root_line: int or None
    :ivar orientation: Orientation of every hex in the file
    :vartype orientation: HexOrientation
    :ivar offset: Offset of every stamp that does not set its own
    :vartype offset: LineOffset
    :ivar code_width: Number of characters in every code
    :vartype code_width: int
    """

    root: str | None = None
    root_line: int | None = None
    orientation: HexOrientation = HexOrientation.POINTY
    offset: LineOffset = LineOffset.SECOND
    code_width: int = 1


@dataclass
class TileDefinition:
    """
    A tile definition.

    :ivar code: Code that grids use to refer to this tile
    :vartype code: str
    :ivar name: Identifier the game uses for this kind of hex
    :vartype name: str
    :ivar line: Line number of the tile line
    :vartype line: int
    :ivar properties: Property values by name
    :vartype properties: dict[str, str]
    """

    code: str
    name: str
    line: int
    properties: dict[str, str] = field(default_factory=dict)


@dataclass
class StampDefinition:
    """
    A stamp definition.

    :ivar code: Code that grids use to refer to this stamp
    :vartype code: str
    :ivar name: Identifier the game uses for this stamp
    :vartype name: str
    :ivar line: Line number of the stamp line
    :vartype line: int
    :ivar size: Grid size as (width, height)
    :vartype size: tuple[int, int] or None
    :ivar origin: Origin given by an origin line, or None if not given
    :vartype origin: tuple[int, int] or None
    :ivar origin_line: Line number of the origin line, or None if not given
    :vartype origin_line: int or None
    :ivar offset: The stamp's offset: its own, or the header's if it set none
    :vartype offset: LineOffset or None
    :ivar flags: Flags that were written
    :vartype flags: set[str]
    :ivar properties: Property values by name
    :vartype properties: dict[str, str]
    :ivar grid: Each grid cell's code, or None for null, by (col, row)
    :vartype grid: dict[tuple[int, int], str or None]
    :ivar cell_lines: Line number of the grid line holding each cell
    :vartype cell_lines: dict[tuple[int, int], int]
    :ivar has_grid: Whether a grid was read
    :vartype has_grid: bool
    """

    code: str
    name: str
    line: int
    size: tuple[int, int] | None = None
    origin: GridPosition | None = None
    origin_line: int | None = None
    offset: LineOffset | None = None
    flags: set[str] = field(default_factory=set)
    properties: dict[str, str] = field(default_factory=dict)
    grid: dict[GridPosition, str | None] = field(default_factory=dict)
    cell_lines: dict[GridPosition, int] = field(default_factory=dict)
    has_grid: bool = False

    def get_origin(self) -> GridPosition:
        """
        Get the stamp's origin: the one given by its origin line, or the
        center cell if it has none.

        The center cell rounds toward the top left for even sizes.

        :returns: The origin as (col, row)
        :rtype: tuple[int, int]
        :raises ValueError: If the stamp has neither an origin nor a size
        """
        if self.origin is not None:
            return self.origin
        if self.size is None:
            raise ValueError(f"Stamp {self.code} has no origin and no size")
        width, height = self.size
        return (width - 1) // 2, (height - 1) // 2

    def get_positions_in_file_order(self) -> list[GridPosition]:
        """
        Get the grid's positions in the order their codes appear in the file.

        :returns: Grid positions, in file order
        :rtype: list[tuple[int, int]]
        """
        # Cells are stored by (col, row), but were read line by line. Each
        # cell remembers its line, and sorting is stable, so cells on the same
        # line keep the order they were read in.
        positions = list(self.grid)
        positions.sort(key=self.cell_lines.__getitem__)
        return positions


@dataclass
class HexMapDocument:
    """
    Everything read from a hex map file, in the order it appeared.

    :ivar settings: File-wide settings
    :vartype settings: HexMapSettings
    :ivar tiles: Tile definitions
    :vartype tiles: list[TileDefinition]
    :ivar stamps: Stamp definitions
    :vartype stamps: list[StampDefinition]
    """

    settings: HexMapSettings
    tiles: list[TileDefinition] = field(default_factory=list)
    stamps: list[StampDefinition] = field(default_factory=list)
