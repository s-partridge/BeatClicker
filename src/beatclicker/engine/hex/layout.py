"""
Mapping between hex grid coordinates and world points.

HexLayout places a hex grid in the world: it gives the world position of any
hex's center and corners, and finds the hex at any world position.

Two coordinate spaces meet here. Hex grids follow reading order, like map
files: rows increase downward. The world follows the engine's convention: x
increases to the right and y increases upward. HexLayout converts between them,
so a grid appears in the world the way it is stored, with row 0 at the top.

Classes:
    HexLayout: Converts between hex coordinates and world points
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.math.vec2 import Vec2


@dataclass(frozen=True, slots=True)
class _OrientationMatrix:
    """
    Coefficients for converting between axial coordinates and grid-space points.

    forward_* convert axial to point; inverse_* convert point to axial.
    start_angle is the angle of the first corner, in sixths of a turn.
    """

    forward_qx: float
    forward_rx: float
    forward_qy: float
    forward_ry: float
    inverse_xq: float
    inverse_yq: float
    inverse_xr: float
    inverse_yr: float
    start_angle: float


# Conversion coefficients for each orientation, for a hex with a
# center-to-corner size of 1.
#
# These coefficients are in grid space, where rows increase downward, as in the
# standard hex grid references. HexLayout converts grid space to the y-up
# world by negating y; see hex_to_point() and point_to_fractional().
#
# The forward coefficients are the steps through grid space taken by one unit
# of q and one unit of r:
#
# - A regular pointy-top hex is sqrt(3) wide and 2 tall. Neighbors in a row
#   are one full width apart, so +q is (sqrt(3), 0). Adjacent rows overlap by
#   a quarter of a hex's height, so rows are 1.5 apart, and +r moves down one
#   row and half a hex right: (sqrt(3)/2, 1.5).
# - A regular flat-top hex is 2 wide and sqrt(3) tall. Adjacent columns
#   overlap by a quarter of a hex's width, so columns are 1.5 apart. +q moves
#   one column right and half a hex down: (1.5, sqrt(3)/2). +r moves straight
#   down one full height: (0, sqrt(3)).
#
# The inverse coefficients are the inverse of that 2x2 forward matrix.
#
# Corners are 60 degrees apart, and start_angle places the first one, in
# sixths of a turn. Pointy-top hexes start half a sixth (30 degrees) around,
# which puts corners at the top and bottom. Flat-top hexes start at 0, which
# puts corners at the left and right.
_SQRT3 = math.sqrt(3.0)
_ORIENTATION_MATRICES: dict[HexOrientation, _OrientationMatrix] = {
    HexOrientation.POINTY: _OrientationMatrix(
        forward_qx=_SQRT3, forward_rx=_SQRT3 / 2.0,
        forward_qy=0.0, forward_ry=1.5,
        inverse_xq=_SQRT3 / 3.0, inverse_yq=-1.0 / 3.0,
        inverse_xr=0.0, inverse_yr=2.0 / 3.0,
        start_angle=0.5,
    ),
    HexOrientation.FLAT: _OrientationMatrix(
        forward_qx=1.5, forward_rx=0.0,
        forward_qy=_SQRT3 / 2.0, forward_ry=_SQRT3,
        inverse_xq=2.0 / 3.0, inverse_yq=0.0,
        inverse_xr=-1.0 / 3.0, inverse_yr=_SQRT3 / 3.0,
        start_angle=0.0,
    ),
}


@lru_cache(maxsize=None)
def _get_corner_offsets(orientation: HexOrientation, size: Vec2) -> tuple[tuple[float, float], ...]:
    """
    Get the world offsets from a hex's center to its corners.

    These are the same for every hex, so each combination is calculated once. A
    game only has a few.

    :param orientation: Orientation of the hexes
    :type orientation: HexOrientation
    :param size: Center-to-corner distance along x and y, in world units
    :type size: Vec2
    :returns: (x, y) offsets in clockwise order, matching the grid's direction
              order
    :rtype: tuple[tuple[float, float], ...]
    """
    # Corners lie one size from the center, 60 degrees apart, starting at the
    # orientation's start angle. The angles are measured in grid space, where
    # increasing angle runs clockwise as displayed. Negating the grid-space y
    # offset places each corner in the world without changing where it appears,
    # so the order stays clockwise.
    start_angle = _ORIENTATION_MATRICES[orientation].start_angle
    angles = [2.0 * math.pi * (start_angle + corner) / 6.0 for corner in range(6)]
    return tuple((size.x * math.cos(angle), -size.y * math.sin(angle)) for angle in angles)


@dataclass(frozen=True, slots=True)
class HexLayout:
    """
    Converts between axial hex coordinates and world points.

    The grid appears in the world as it is stored: rows increase downward
    (toward -y) and columns increase to the right (toward +x).

    Size is the distance from a hex's center to its corners, in world units.
    Separate x and y sizes allow hexes that are stretched or squashed along one
    axis; equal sizes produce regular hexes. A regular pointy-top hex is
    sqrt(3) * size wide and 2 * size tall; a regular flat-top hex is
    2 * size wide and sqrt(3) * size tall.

    :ivar orientation: Orientation of the hexes
    :vartype orientation: HexOrientation
    :ivar size: Center-to-corner distance along x and y, in world units
    :vartype size: Vec2
    :ivar origin: World point at the center of hex (0, 0)
    :vartype origin: Vec2
    """

    orientation: HexOrientation
    size: Vec2
    origin: Vec2 = Vec2()

    def hex_to_point(self, coord: HexCoord) -> Vec2:
        """
        Get the world position of a hex's center.

        :param coord: The hex
        :type coord: HexCoord
        :returns: The center point
        :rtype: Vec2
        """
        # Find the grid-space center for a unit-size hex and scale it by the
        # layout's size. Grid-space y increases downward and world y increases
        # upward, so the grid-space y offset is subtracted from the origin.
        matrix = _ORIENTATION_MATRICES[self.orientation]
        x = (matrix.forward_qx * coord.q + matrix.forward_rx * coord.r) * self.size.x
        grid_y = (matrix.forward_qy * coord.q + matrix.forward_ry * coord.r) * self.size.y
        return Vec2(self.origin.x + x, self.origin.y - grid_y)

    def point_to_hex(self, point: Vec2) -> HexCoord:
        """
        Get the hex containing a world point.

        :param point: The world point
        :type point: Vec2
        :returns: The hex containing the point
        :rtype: HexCoord
        """
        q, r = self.point_to_fractional(point)
        return HexCoord.from_fractional(q, r)

    def point_to_fractional(self, point: Vec2) -> tuple[float, float]:
        """
        Get the fractional axial coordinates of a world point.

        :param point: The world point
        :type point: Vec2
        :returns: Fractional (q, r)
        :rtype: tuple[float, float]
        """
        # Undo the origin and size, and negate y to return from the y-up world
        # to grid space, where y increases downward. Then apply the inverse
        # coefficients.
        matrix = _ORIENTATION_MATRICES[self.orientation]
        unit_x = (point.x - self.origin.x) / self.size.x
        unit_grid_y = (self.origin.y - point.y) / self.size.y
        q = matrix.inverse_xq * unit_x + matrix.inverse_yq * unit_grid_y
        r = matrix.inverse_xr * unit_x + matrix.inverse_yr * unit_grid_y
        return q, r

    def get_corners(self, coord: HexCoord) -> list[Vec2]:
        """
        Get the world positions of a hex's six corners.

        :param coord: The hex
        :type coord: HexCoord
        :returns: Corner points in clockwise order, matching the grid's
                  direction order
        :rtype: list[Vec2]
        """
        center = self.hex_to_point(coord)
        return [Vec2(center.x + x, center.y + y)
                for x, y in _get_corner_offsets(self.orientation, self.size)]

    def get_edge_ends(self, coord: HexCoord) -> list[Vec2]:
        """
        Get the corner at the clockwise end of each of a hex's edges.

        Each edge starts where the one before it ends, so together these are all
        six corners.

        :param coord: The hex
        :type coord: HexCoord
        :returns: The corners, ordered by the direction that each edge faces
        :rtype: list[Vec2]
        """
        corners = self.get_corners(coord)
        # On a pointy-top hex, direction 0 is right, and that edge ends at the
        # first corner, on the lower right. On a flat-top hex, direction 0 is
        # lower right, and that edge ends at the second corner.
        if self.orientation is HexOrientation.POINTY:
            return corners
        return [*corners[1:], corners[0]]
