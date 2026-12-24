"""
Hex grid orientation.

Hex grids are drawn either pointy-top or flat-top. Orientation determines
which grid lines are straight and which are offset by half a hex, and how
axial coordinates map to points in 2D space.

Classes:
    HexOrientation: Enum of pointy-top and flat-top orientations
"""

from enum import Enum


class HexOrientation(Enum):
    """
    Orientation of hexes in a grid.

    POINTY hexes have a vertex at the top. Rows are straight lines, and
    alternate rows are offset horizontally by half a hex.

    FLAT hexes have an edge at the top. Columns are straight lines, and
    alternate columns are offset vertically by half a hex.
    """

    POINTY = "pointy"
    FLAT = "flat"
