"""
Conversion between offset and axial hex coordinates.

Offset coordinates (col, row) address hexes as a rectangular grid, which is
convenient for storage and display. Every other straight line of hexes is
shifted by half a hex, so the column offset to a given neighbor differs
between shifted and unshifted lines. Offset coordinates therefore cannot be
added directly; convert to axial (HexCoord) for any geometric operation.

Classes:
    OffsetConvention: Describes an offset layout and converts to and from axial
"""

from __future__ import annotations

from dataclasses import dataclass

from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.orientation import HexOrientation


@dataclass(frozen=True, slots=True)
class OffsetConvention:
    """
    Offset coordinate layout of a hex grid.

    For pointy-top grids, rows are the straight lines and shifted rows move
    right by half a hex. For flat-top grids, columns are the straight lines
    and shifted columns move down by half a hex.

    :ivar orientation: Orientation of the grid
    :vartype orientation: HexOrientation
    :ivar odd_lines_shifted: True if odd-numbered lines are shifted; False if
                             even-numbered lines are shifted
    :vartype odd_lines_shifted: bool
    """

    orientation: HexOrientation
    odd_lines_shifted: bool

    @classmethod
    def from_shifted_line(cls, orientation: HexOrientation,
                          line_index: int, is_shifted: bool) -> OffsetConvention:
        """
        Create a convention from the shift state of a single line.

        Useful when a grid's first line sits at an arbitrary board position,
        such as a map section placed at an origin.

        :param orientation: Orientation of the grid
        :type orientation: HexOrientation
        :param line_index: Index of a row (pointy-top) or column (flat-top)
        :type line_index: int
        :param is_shifted: Whether that line is shifted
        :type is_shifted: bool
        :returns: The convention consistent with that line
        :rtype: OffsetConvention
        """
        line_is_odd = line_index % 2 == 1
        return cls(orientation, line_is_odd == is_shifted)

    def is_line_shifted(self, line_index: int) -> bool:
        """
        Check whether a row (pointy-top) or column (flat-top) is shifted.

        :param line_index: Index of the line
        :type line_index: int
        :returns: True if the line is shifted
        :rtype: bool
        """
        return (line_index % 2 == 1) == self.odd_lines_shifted

    def to_axial(self, col: int, row: int) -> HexCoord:
        """
        Convert offset coordinates to axial.

        :param col: Offset column
        :type col: int
        :param row: Offset row
        :type row: int
        :returns: The equivalent axial coordinate
        :rtype: HexCoord
        """
        if self.orientation is HexOrientation.POINTY:
            return HexCoord(col - self._get_line_adjustment(row), row)
        return HexCoord(col, row - self._get_line_adjustment(col))

    def from_axial(self, coord: HexCoord) -> tuple[int, int]:
        """
        Convert an axial coordinate to offset coordinates.

        :param coord: The axial coordinate
        :type coord: HexCoord
        :returns: (col, row)
        :rtype: tuple[int, int]
        """
        if self.orientation is HexOrientation.POINTY:
            return coord.q + self._get_line_adjustment(coord.r), coord.r
        return coord.q, coord.r + self._get_line_adjustment(coord.q)

    def _get_line_adjustment(self, line_index: int) -> int:
        """
        Get the axial correction for a line index.

        Floor division and bitwise AND on Python integers behave as
        two's-complement, so negative line indices are handled correctly.

        :param line_index: Row (pointy-top) or column (flat-top) index
        :type line_index: int
        :returns: Amount subtracted from the offset coordinate to get axial
        :rtype: int
        """
        if self.odd_lines_shifted:
            return (line_index - (line_index & 1)) // 2
        return (line_index + (line_index & 1)) // 2
