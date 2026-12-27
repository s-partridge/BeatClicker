"""
Hex grid math.

Pure value types and functions for hex grids, with no engine lifecycle.
Systems, Entities, Components, and Widgets use these to place, measure,
and draw hexes.

Geometry is done in axial coordinates (HexCoord). Offset coordinates are for
storage and display, and are converted with an OffsetConvention. HexLayout
maps axial coordinates to and from world points. See
docs/hex-coordinates.md for an explanation of each coordinate system.

Classes:
    HexCoord: Immutable axial hex coordinate
    HexOrientation: Pointy-top or flat-top orientation
    OffsetConvention: Offset layout description and axial conversion
    HexLayout: Conversion between hexes and world points
    HexStrip: An unbroken line of hexes and the points along its sides
    ReachableHexes: Where a piece can go, and how it gets there

Functions:
    build_hex_strips: Group hexes into strips
    find_reachable_hexes: Find every hex within a movement allowance
    get_hexes_in_radius: All hexes within a distance of a center hex
    get_ring: All hexes at exactly a distance from a center hex
"""

from beatclicker.engine.hex.hex_coord import (
    HEX_DIRECTIONS,
    HexCoord,
    get_hexes_in_radius,
    get_ring,
)
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.hex.offset import OffsetConvention
from beatclicker.engine.hex.orientation import HexOrientation
from beatclicker.engine.hex.reachability import ReachableHexes, find_reachable_hexes
from beatclicker.engine.hex.strip import HexStrip, build_hex_strips

__all__ = [
    "HEX_DIRECTIONS",
    "HexCoord",
    "HexLayout",
    "HexOrientation",
    "HexStrip",
    "OffsetConvention",
    "ReachableHexes",
    "build_hex_strips",
    "find_reachable_hexes",
    "get_hexes_in_radius",
    "get_ring",
]
