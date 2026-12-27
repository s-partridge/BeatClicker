"""
Grouping of hexes into strips, for drawing many hexes efficiently.

A strip is an unbroken line of hexes that share edges: part of a row on a
pointy-top grid, or part of a column on a flat-top grid. Its outside is two
zigzag sides, so a whole strip, or any stretch of one, can be filled as a single
polygon and outlined with a few long lines instead of hex by hex.

Classes:
    HexStrip: An unbroken line of hexes and the points along its sides

Functions:
    build_hex_strips: Group hexes into strips
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import chain
from typing import Iterable

from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.math.vec2 import Vec2

# Which of a hex's corners, numbered as in HexLayout.get_corners(), lie along
# each side of a strip, in the direction the strip runs. The first and last
# corner of each side are shared with the neighboring hexes in the strip.
#
# - Pointy-top strips run right. The first side is the top (upper left, top,
#   upper right), and the second is the bottom (lower left, bottom, lower right).
# - Flat-top strips run down. The first side is the right (upper right, right,
#   lower right), and the second is the left (upper left, left, lower left).
_SIDE_CORNERS: dict[HexOrientation, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    HexOrientation.POINTY: ((3, 4, 5), (2, 1, 0)),
    HexOrientation.FLAT: ((5, 0, 1), (4, 3, 2)),
}

# The directions, as indices into HEX_DIRECTIONS, of the hexes across each
# hex's two edges on each side of a strip, in the direction the strip runs.
#
# - Pointy-top: upper left and upper right, then lower left and lower right.
# - Flat-top: upper right and lower right, then upper left and lower left.
_SIDE_DIRECTIONS: dict[HexOrientation, tuple[tuple[int, int], tuple[int, int]]] = {
    HexOrientation.POINTY: ((4, 5), (2, 1)),
    HexOrientation.FLAT: ((5, 0), (3, 2)),
}


@dataclass(frozen=True, slots=True)
class HexStrip:
    """
    An unbroken line of hexes and the points along its sides.

    Each side of a strip of n hexes has 2n + 1 points. Points at even positions
    are where hexes meet, so hex i lies between positions 2i and 2i + 2 on both
    sides, and the edge between two hexes joins the same even position on each.

    Each side has 2n edges. Edge i joins points i and i + 1.

    :ivar coords: The hexes, in order along the strip
    :vartype coords: list[HexCoord]
    :ivar first_side: Points along the top (pointy-top) or right (flat-top)
    :vartype first_side: list[tuple[float, float]]
    :ivar second_side: Points along the bottom (pointy-top) or left (flat-top)
    :vartype second_side: list[tuple[float, float]]
    :ivar first_neighbors: The hex position across each edge of the first side,
                           whether or not there is a hex there
    :vartype first_neighbors: list[HexCoord]
    :ivar second_neighbors: The hex position across each edge of the second
                            side, whether or not there is a hex there
    :vartype second_neighbors: list[HexCoord]
    :ivar minimum: Smallest x and y of any point
    :vartype minimum: Vec2
    :ivar maximum: Largest x and y of any point
    :vartype maximum: Vec2
    """

    coords: list[HexCoord]
    first_side: list[tuple[float, float]]
    second_side: list[tuple[float, float]]
    first_neighbors: list[HexCoord]
    second_neighbors: list[HexCoord]
    minimum: Vec2
    maximum: Vec2


def build_hex_strips(layout: HexLayout, coords: Iterable[HexCoord],
                     max_length: int | None = None) -> list[HexStrip]:
    """
    Group hexes into the longest possible strips.

    :param layout: Places the hexes, and decides which way strips run
    :type layout: HexLayout
    :param coords: The hexes. Duplicates are ignored.
    :type coords: Iterable[HexCoord]
    :param max_length: Most hexes in one strip, or None for no limit. Longer
                       lines are split. Defaults to None.
    :type max_length: int or None
    :returns: Strips ordered by row, then left to right (pointy-top), or by
              column, then top to bottom (flat-top)
    :rtype: list[HexStrip]
    """
    pointy = layout.orientation is HexOrientation.POINTY
    get_sort_key = _get_row_key if pointy else _get_column_key
    step = HexCoord(1, 0) if pointy else HexCoord(0, 1)

    # In sorted order, each hex either continues the current strip or starts
    # a new one
    groups: list[list[HexCoord]] = []
    for coord in sorted(set(coords), key=get_sort_key):
        if groups and coord == groups[-1][-1] + step and len(groups[-1]) != max_length:
            groups[-1].append(coord)
        else:
            groups.append([coord])
    return [_build_strip(layout, group) for group in groups]


def _build_strip(layout: HexLayout, coords: list[HexCoord]) -> HexStrip:
    """
    Build a strip from adjacent hexes.

    :param layout: Places the hexes
    :type layout: HexLayout
    :param coords: The hexes, in order along the strip
    :type coords: list[HexCoord]
    :returns: The strip
    :rtype: HexStrip
    """
    hex_corners = [[corner.to_tuple() for corner in layout.get_corners(coord)]
                   for coord in coords]

    sides = []
    for start, middle, end in _SIDE_CORNERS[layout.orientation]:
        # Each hex's end corner is the next hex's start corner, so only the
        # last hex contributes its own
        side = list(chain.from_iterable((corners[start], corners[middle])
                                        for corners in hex_corners))
        side.append(hex_corners[-1][end])
        sides.append(side)

    neighbors = [[coord.get_neighbor(direction) for coord in coords for direction in directions]
                 for directions in _SIDE_DIRECTIONS[layout.orientation]]

    xs, ys = zip(*sides[0], *sides[1])
    return HexStrip(coords, sides[0], sides[1], neighbors[0], neighbors[1],
                    Vec2(min(xs), min(ys)), Vec2(max(xs), max(ys)))


def _get_row_key(coord: HexCoord) -> tuple[int, int]:
    """
    Get a hex's row and position in it, for sorting a pointy-top grid.

    :param coord: The hex
    :type coord: HexCoord
    :returns: (r, q)
    :rtype: tuple[int, int]
    """
    return coord.r, coord.q


def _get_column_key(coord: HexCoord) -> tuple[int, int]:
    """
    Get a hex's column and position in it, for sorting a flat-top grid.

    :param coord: The hex
    :type coord: HexCoord
    :returns: (q, r)
    :rtype: tuple[int, int]
    """
    return coord.q, coord.r
