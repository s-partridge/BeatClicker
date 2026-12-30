"""
Board of hexes that pieces can be on.

Classes:
    BoardPlace: Somewhere a piece can be, covering one or more hexes
    HexBoard: SceneEntity that divides a set of hexes into places
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable

from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.scene_entity import SceneEntity

if TYPE_CHECKING:
    from beatclicker.engine.entity import Entity


class BoardPlace:
    """
    Somewhere a piece can be, covering one or more hexes.

    Any number of pieces can be in a place. Whether they are allowed to is up to
    the game.

    A piece's HexPlacementComponent decides where the piece is. The place only
    lists the pieces that say they are here. It does not own them, and only
    HexPlacementComponent changes the list.

    Instance Variables
    ==================

    :ivar hexes: The hexes the place covers
    :vartype hexes: frozenset[HexCoord]
    :ivar kind: What kind of place this is, for the game's use. Empty for
                hexes that are not part of a named place.
    :vartype kind: str
    :ivar position: The middle of the place, in the board's local space
    :vartype position: Vec2
    :ivar neighbors: The places next to this one, each listed once. HexBoard
                     fills this in when it creates the board.
    :vartype neighbors: tuple[BoardPlace, ...]
    :ivar _pieces: The pieces here, in the order they arrived
    :vartype _pieces: list[Entity]
    """

    def __init__(self, hexes: frozenset[HexCoord], kind: str, position: Vec2) -> None:
        """
        Initialize a place with no pieces and no neighbors.

        :param hexes: The hexes the place covers
        :type hexes: frozenset[HexCoord]
        :param kind: What kind of place this is
        :type kind: str
        :param position: The middle of the place, in the board's local space
        :type position: Vec2
        """
        self.hexes: frozenset[HexCoord] = hexes
        self.kind: str = kind
        self.position: Vec2 = position
        self.neighbors: tuple[BoardPlace, ...] = ()
        self._pieces: list[Entity] = []

    @property
    def pieces(self) -> tuple[Entity, ...]:
        """
        Get the pieces here.

        :returns: The pieces, in the order they arrived
        :rtype: tuple[Entity, ...]
        """
        return tuple(self._pieces)

    def add_piece(self, piece: Entity) -> None:
        """
        List a piece as being here. Called only by HexPlacementComponent.

        :param piece: The piece
        :type piece: Entity
        """
        self._pieces.append(piece)

    def remove_piece(self, piece: Entity) -> None:
        """
        Stop listing a piece. Called only by HexPlacementComponent.

        :param piece: The piece
        :type piece: Entity
        """
        self._pieces.remove(piece)


class HexBoard(SceneEntity):
    """
    SceneEntity that divides a set of hexes into places.

    Each hex belongs to exactly one place. Groups of hexes, such as the hexes of
    a planet, form one place together. Every other hex is a place by itself.

    The places form a graph, in which each is linked to the places next to it.
    Going from one place to another is a single step, whatever their size.
    find_reachable() can search it.

    The board does not draw itself. Add a HexGridDrawComponent with the same
    layout for that. To point out some of its places, give the lines from
    get_border() or get_hex_outlines() to a LineDrawComponent.

    Instance Variables
    ==================

    :ivar layout: Places the hexes in the board's local space
    :vartype layout: HexLayout
    :ivar _places: The place each hex belongs to
    :vartype _places: dict[HexCoord, BoardPlace]
    :ivar _across: What is across each of a hex's six edges, ordered by
                   direction: a place, or None where the board ends
    :vartype _across: dict[HexCoord, tuple[BoardPlace or None, ...]]
    """

    def __init__(self, layout: HexLayout, hexes: Iterable[HexCoord],
                 groups: Iterable[tuple[str, Iterable[HexCoord]]] = (),
                 name: str | None = None) -> None:
        """
        Initialize the board.

        :param layout: Places the hexes in the board's local space
        :type layout: HexLayout
        :param hexes: Every hex on the board
        :type hexes: Iterable[HexCoord]
        :param groups: The kind and hexes of each place that is named or covers
                       several hexes. Defaults to none.
        :type groups: Iterable[tuple[str, Iterable[HexCoord]]]
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :raises ValueError: If a group is empty, has a hex that is not on the
                            board, or shares a hex with another group
        """
        super().__init__(name=name)
        self.layout: HexLayout = layout
        self._places: dict[HexCoord, BoardPlace] = {}
        self._across: dict[HexCoord, tuple[BoardPlace | None, ...]] = {}

        all_hexes = frozenset(hexes)
        for kind, group in groups:
            group_hexes = frozenset(group)
            if not group_hexes or not group_hexes <= all_hexes:
                raise ValueError(f"A {kind!r} place must cover hexes that are on the board")
            if not group_hexes.isdisjoint(self._places):
                raise ValueError(f"A {kind!r} place shares a hex with another place")
            self._add_place(group_hexes, kind)
        for coord in all_hexes - self._places.keys():
            self._add_place(frozenset([coord]), "")
        self._link_places()

    @property
    def places(self) -> list[BoardPlace]:
        """
        Get every place on the board.

        :returns: The places, each listed once
        :rtype: list[BoardPlace]
        """
        return list(dict.fromkeys(self._places.values()))

    def get_place(self, coord: HexCoord) -> BoardPlace | None:
        """
        Get the place that a hex belongs to.

        :param coord: The hex
        :type coord: HexCoord
        :returns: The place, or None if the hex is not on the board
        :rtype: BoardPlace or None
        """
        return self._places.get(coord)

    def get_hex_at(self, world_point: Vec2) -> HexCoord | None:
        """
        Get the hex at a point in the world.

        :param world_point: The point
        :type world_point: Vec2
        :returns: The hex, or None if the point is not on the board
        :rtype: HexCoord or None
        """
        local_point = self.root_transform.local_to_world.inverse().transform_point(world_point)
        coord = self.layout.point_to_hex(local_point)
        return coord if coord in self._places else None

    def get_border(self, places: Iterable[BoardPlace]) -> list[list[Vec2]]:
        """
        Get the lines around the outside of some places.

        :param places: The places. They do not have to be next to each other.
        :type places: Iterable[BoardPlace]
        :returns: One closed line for each separate group of places, and one for
                  each hole in a group. Each ends at the point where it starts.
                  Points are in the board's local space.
        :rtype: list[list[Vec2]]
        """
        included = dict.fromkeys(places)
        # The edges that have something else across them. A dict keeps them in
        # order.
        remaining = dict.fromkeys(
            (coord, direction) for place in included for coord in place.hexes
            for direction, across in enumerate(self._across[coord]) if across not in included)

        lines = []
        while remaining:
            edge = start = next(iter(remaining))
            line = []
            while True:
                del remaining[edge]
                coord, direction = edge
                line.append(self.layout.get_edge_ends(coord)[direction])
                # Three hexes meet at the end of the edge: this one, the one
                # across the edge, and the one across this hex's next edge. If
                # the last one is not included, the border follows this hex
                # around the corner. If it is, the border continues along it.
                turn = (direction + 1) % 6
                if self._across[coord][turn] not in included:
                    edge = coord, turn
                else:
                    edge = coord.get_neighbor(turn), (direction - 1) % 6
                if edge == start:
                    break
            line.append(line[0])
            lines.append(line)
        return lines

    def get_hex_outlines(self, places: Iterable[BoardPlace]) -> list[list[Vec2]]:
        """
        Get the lines around every hex of some places, including the outside.

        :param places: The places. They do not have to be next to each other.
        :type places: Iterable[BoardPlace]
        :returns: The lines. Points are in the board's local space.
        :rtype: list[list[Vec2]]
        """
        included = dict.fromkeys(places)
        lines = self.get_border(included)
        for place in included:
            for coord in place.hexes:
                # Three edges in a row. The other three belong to the neighbors
                # on that side, or to the border.
                ends = self.layout.get_edge_ends(coord)
                lines.append([ends[5], ends[0], ends[1], ends[2]])
        return lines

    def _add_place(self, hexes: frozenset[HexCoord], kind: str) -> None:
        """
        Make a place that covers some hexes.

        :param hexes: The hexes
        :type hexes: frozenset[HexCoord]
        :param kind: What kind of place it is
        :type kind: str
        """
        centers = [self.layout.hex_to_point(coord) for coord in hexes]
        middle = Vec2(sum(center.x for center in centers) / len(centers),
                      sum(center.y for center in centers) / len(centers))
        place = BoardPlace(hexes, kind, middle)
        for coord in hexes:
            self._places[coord] = place

    def _link_places(self) -> None:
        """
        Find what is across every edge, and give every place its neighbors.

        Every place must exist already.
        """
        for coord in self._places:
            self._across[coord] = tuple(map(self._places.get, coord.get_neighbors()))

        for place in self.places:
            # Two places can touch along several edges. A dict keeps one of each,
            # in order.
            beside = (other for coord in place.hexes for other in self._across[coord])
            place.neighbors = tuple(dict.fromkeys(
                other for other in beside if other is not None and other is not place))
