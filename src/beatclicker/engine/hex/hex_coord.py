"""
Axial hex coordinates and grid-independent hex operations.

HexCoord is an immutable axial coordinate (q, r). Axial coordinates make hex
math uniform: translation is addition, distance is a closed formula, and
rotation is a permutation of components. They are independent of orientation;
the same HexCoord describes the same hex whether the grid is drawn pointy-top
or flat-top.

The implicit third cube component s = -q - r is exposed as a property for
algorithms that use cube coordinates.

Classes:
    HexCoord: Immutable axial hex coordinate

Functions:
    get_hexes_in_radius: All hexes within a distance of a center hex
    get_ring: All hexes at exactly a distance from a center hex

Constants:
    HEX_DIRECTIONS: The six unit offsets to adjacent hexes
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HexCoord:
    """
    Immutable axial hex coordinate.

    Supports addition and subtraction with other HexCoords, and
    multiplication by an integer. All operations return new HexCoords.

    Directions are indexed 0 through 5 and proceed clockwise as the grid is
    displayed, with rows increasing downward. Direction 0 is +q:
    HexCoord(1, 0), the neighbor to the right on a pointy-top grid, or to the
    lower right on a flat-top grid. See HEX_DIRECTIONS.

    :ivar q: Axial q component
    :vartype q: int
    :ivar r: Axial r component
    :vartype r: int
    """

    q: int
    r: int

    @classmethod
    def from_fractional(cls, q: float, r: float) -> HexCoord:
        """
        Round fractional axial coordinates to the nearest hex.

        :param q: Fractional axial q component
        :type q: float
        :param r: Fractional axial r component
        :type r: float
        :returns: The hex containing the fractional point
        :rtype: HexCoord
        """
        s = -q - r
        rounded_q = round(q)
        rounded_r = round(r)
        rounded_s = round(s)

        # Rounding each component independently can break the q + r + s = 0
        # constraint. Recompute the component with the largest rounding error
        # from the other two.
        q_error = abs(rounded_q - q)
        r_error = abs(rounded_r - r)
        s_error = abs(rounded_s - s)
        if q_error > r_error and q_error > s_error:
            rounded_q = -rounded_r - rounded_s
        elif r_error > s_error:
            rounded_r = -rounded_q - rounded_s

        return cls(int(rounded_q), int(rounded_r))

    @property
    def s(self) -> int:
        """
        Get the implicit cube s component.

        :returns: -q - r
        :rtype: int
        """
        return -self.q - self.r

    def distance_to(self, other: HexCoord) -> int:
        """
        Get the number of steps between this hex and another.

        :param other: The other hex
        :type other: HexCoord
        :returns: Hex distance
        :rtype: int
        """
        difference = self - other
        # Every step to a neighbor raises one cube component by one, lowers
        # another by one, and leaves the third unchanged. Summing the absolute
        # change in all three components therefore counts each step twice.
        return (abs(difference.q) + abs(difference.r) + abs(difference.s)) // 2

    def get_neighbor(self, direction: int) -> HexCoord:
        """
        Get the adjacent hex in a direction.

        :param direction: Direction index. Values outside 0-5 wrap.
        :type direction: int
        :returns: The adjacent hex
        :rtype: HexCoord
        """
        return self + HEX_DIRECTIONS[direction % 6]

    def get_neighbors(self) -> list[HexCoord]:
        """
        Get all six adjacent hexes.

        :returns: Adjacent hexes in direction order
        :rtype: list[HexCoord]
        """
        return [self + direction for direction in HEX_DIRECTIONS]

    def rotate(self, steps: int, center: HexCoord | None = None) -> HexCoord:
        """
        Rotate this hex around a center in 60-degree steps.

        Positive steps rotate clockwise as the grid is displayed, with rows
        increasing downward; negative steps rotate counterclockwise.

        This is the opposite of positive world rotation (Affine2D,
        TransformComponent), which is counterclockwise. Grid rows run opposite
        to world y, which reverses the sense of rotation between the two. To
        turn a piece's world rotation to match a hex rotation of n steps,
        rotate it by -n * 60 degrees.

        :param steps: Number of 60-degree steps
        :type steps: int
        :param center: Center of rotation. Defaults to the axial origin.
        :type center: HexCoord or None
        :returns: The rotated hex
        :rtype: HexCoord
        """
        if center is None:
            center = HexCoord(0, 0)

        # Rotate the offset from the center, then add the center back
        offset = self - center
        q, r, s = offset.q, offset.r, offset.s

        # The three cube axes are 120 degrees apart. Turning a third of a
        # revolution carries each axis onto the next, which cycles the three
        # components. Turning half a revolution reflects every hex through
        # the center, which negates all three. A 60-degree clockwise step is
        # a half turn combined with a counterclockwise third of a turn, so
        # (q, r, s) becomes (-r, -s, -q).
        for _ in range(steps % 6):
            q, r, s = -r, -s, -q

        return center + HexCoord(q, r)

    def __add__(self, other: HexCoord) -> HexCoord:
        return HexCoord(self.q + other.q, self.r + other.r)

    def __sub__(self, other: HexCoord) -> HexCoord:
        return HexCoord(self.q - other.q, self.r - other.r)

    def __mul__(self, factor: int) -> HexCoord:
        return HexCoord(self.q * factor, self.r * factor)

    def __rmul__(self, factor: int) -> HexCoord:
        return self.__mul__(factor)


# Unit offsets to the six adjacent hexes, clockwise as the grid is displayed,
# with rows increasing downward. On a pointy-top grid the order is right,
# lower right, lower left, left, upper left, upper right. On a flat-top grid it
# is lower right, down, lower left, upper left, up, upper right.
HEX_DIRECTIONS: tuple[HexCoord, ...] = (
    HexCoord(1, 0),
    HexCoord(0, 1),
    HexCoord(-1, 1),
    HexCoord(-1, 0),
    HexCoord(0, -1),
    HexCoord(1, -1),
)


def get_hexes_in_radius(center: HexCoord, radius: int) -> list[HexCoord]:
    """
    Get all hexes within a distance of a center hex, including the center.

    A radius of N returns 3N(N+1) + 1 hexes.

    :param center: The center hex
    :type center: HexCoord
    :param radius: Maximum distance from the center
    :type radius: int
    :returns: Hexes ordered by q, then r
    :rtype: list[HexCoord]
    :raises ValueError: If radius is negative
    """
    if radius < 0:
        raise ValueError(f"Radius must be non-negative, got {radius}")

    # Hex distance equals the largest of the three cube offsets, so a hex is
    # within the radius when |dq|, |dr|, and |ds| are all within it. The outer
    # loop covers every valid dq. For a given dq, ds = -dq - dr, so keeping
    # |ds| within the radius limits dr to [-dq - radius, -dq + radius].
    # Intersecting that range with [-radius, radius] gives the inner bounds.
    hexes = []
    for dq in range(-radius, radius + 1):
        for dr in range(max(-radius, -dq - radius), min(radius, -dq + radius) + 1):
            hexes.append(center + HexCoord(dq, dr))
    return hexes


def get_ring(center: HexCoord, radius: int) -> list[HexCoord]:
    """
    Get all hexes at exactly a distance from a center hex.

    A radius of 0 returns only the center. A radius of N > 0 returns 6N hexes.

    :param center: The center hex
    :type center: HexCoord
    :param radius: Distance from the center
    :type radius: int
    :returns: Hexes in clockwise order
    :rtype: list[HexCoord]
    :raises ValueError: If radius is negative
    """
    if radius < 0:
        raise ValueError(f"Radius must be non-negative, got {radius}")
    if radius == 0:
        return [center]

    # Start at the corner in direction 4, then walk each of the six edges.
    # Walking direction i from corner i + 4 reaches corner i + 5.
    hexes = []
    current = center + HEX_DIRECTIONS[4] * radius
    for direction in range(6):
        for _ in range(radius):
            hexes.append(current)
            current = current.get_neighbor(direction)
    return hexes
