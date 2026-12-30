"""Tests for HexBoard and HexPlacementComponent."""

from collections import Counter
from typing import Iterable

import pytest

from beatclicker.engine.components.hex_placement_component import HexPlacementComponent
from beatclicker.engine.hex import (
    HexCoord,
    HexLayout,
    HexOrientation,
    find_reachable,
    get_hexes_in_radius,
    get_ring,
)
from beatclicker.engine.hex_board import BoardPlace, HexBoard
from beatclicker.engine.math import Vec2
from beatclicker.engine.scene_entity import SceneEntity

LAYOUT = HexLayout(HexOrientation.POINTY, Vec2(1.0, 1.0))
HEXES = get_hexes_in_radius(HexCoord(0, 0), 5)
PLANET = get_hexes_in_radius(HexCoord(2, 0), 1)


class Piece(SceneEntity):
    """A piece with a placement."""

    def __init__(self, board: HexBoard, coord: HexCoord) -> None:
        super().__init__()
        self.placement = HexPlacementComponent(self, self.root_transform, board,
                                               board.get_place(coord))
        self.add_component(self.placement)


@pytest.fixture
def board() -> HexBoard:
    return HexBoard(LAYOUT, HEXES, [("planet", PLANET), ("asteroid", [HexCoord(-3, 0)])])


# --- Places ---

class TestPlaces:
    def test_grouped_hexes_are_one_place(self, board: HexBoard) -> None:
        planet = board.get_place(HexCoord(2, 0))
        assert planet.kind == "planet"
        assert planet.hexes == set(PLANET)
        assert all(board.get_place(coord) is planet for coord in PLANET)

    def test_other_hexes_are_places_by_themselves(self, board: HexBoard) -> None:
        place = board.get_place(HexCoord(0, 0))
        assert place.kind == ""
        assert place.hexes == {HexCoord(0, 0)}

    def test_every_hex_belongs_to_one_place(self, board: HexBoard) -> None:
        covered = [coord for place in board.places for coord in place.hexes]
        assert len(covered) == len(HEXES)
        assert set(covered) == set(HEXES)

    def test_position_is_the_middle(self, board: HexBoard) -> None:
        planet = board.get_place(HexCoord(1, 0))
        center = LAYOUT.hex_to_point(HexCoord(2, 0))
        assert planet.position.to_tuple() == pytest.approx(center.to_tuple())

    def test_hex_off_the_board_has_no_place(self, board: HexBoard) -> None:
        assert board.get_place(HexCoord(6, 0)) is None

    @pytest.mark.parametrize("groups", [
        [("planet", [])],
        [("planet", [HexCoord(9, 9)])],
        [("planet", PLANET), ("asteroid", [HexCoord(2, 0)])],
    ])
    def test_invalid_groups(self, groups: list[tuple[str, list[HexCoord]]]) -> None:
        with pytest.raises(ValueError):
            HexBoard(LAYOUT, HEXES, groups)

    def test_hex_at_a_point_follows_the_boards_transform(self, board: HexBoard) -> None:
        board.root_transform.position = Vec2(100.0, 50.0)
        board.root_transform.rotation = 0.5
        point = board.root_transform.local_to_world.transform_point(
            LAYOUT.hex_to_point(HexCoord(-3, 0)))
        assert board.get_hex_at(point) == HexCoord(-3, 0)
        assert board.get_hex_at(Vec2(0.0, 0.0)) is None


# --- Neighbors ---

def get_hexes(places: Iterable[BoardPlace]) -> set[HexCoord]:
    """Get every hex that some places cover."""
    return {coord for place in places for coord in place.hexes}


class TestNeighbors:
    def test_single_hex_is_beside_the_six_around_it(self, board: HexBoard) -> None:
        coord = HexCoord(-2, 3)
        neighbors = board.get_place(coord).neighbors
        assert len(neighbors) == 6
        assert get_hexes(neighbors) == set(coord.get_neighbors())

    def test_hex_at_the_edge_has_only_neighbors_on_the_board(self, board: HexBoard) -> None:
        corner = HexCoord(5, 0)
        neighbors = board.get_place(corner).neighbors
        assert get_hexes(neighbors) == set(corner.get_neighbors()) & set(HEXES)
        assert len(neighbors) == 3

    def test_group_is_beside_every_hex_around_it(self, board: HexBoard) -> None:
        """A ring around 7 hexes has 12, and touches the group along 18 edges."""
        neighbors = board.get_place(HexCoord(2, 0)).neighbors
        assert len(neighbors) == 12
        assert get_hexes(neighbors) == set(get_ring(HexCoord(2, 0), 2))

    def test_group_is_listed_once_by_each_place_beside_it(self, board: HexBoard) -> None:
        planet = board.get_place(HexCoord(2, 0))
        for place in planet.neighbors:
            assert place.neighbors.count(planet) == 1

    def test_links_go_both_ways(self, board: HexBoard) -> None:
        for place in board.places:
            assert place not in place.neighbors
            assert all(place in neighbor.neighbors for neighbor in place.neighbors)


# --- Borders ---

FLAT_LAYOUT = HexLayout(HexOrientation.FLAT, Vec2(1.0, 1.0))

# An unordered pair of points, rounded so that hexes agree on their shared corners
Edge = frozenset[tuple[float, float]]


def get_edge(start: Vec2, end: Vec2) -> Edge:
    """Make an edge that does not depend on the order of its ends."""
    return frozenset((round(point.x, 6), round(point.y, 6)) for point in (start, end))


def get_edges(lines: list[list[Vec2]]) -> list[Edge]:
    """Get every edge along some lines, including any that are repeated."""
    return [get_edge(start, end) for line in lines for start, end in zip(line, line[1:])]


def count_hex_edges(layout: HexLayout, coords: Iterable[HexCoord]) -> Counter[Edge]:
    """Count how many of some hexes have each edge."""
    edges: Counter[Edge] = Counter()
    for coord in coords:
        corners = layout.get_corners(coord)
        edges.update(get_edge(corners[index - 1], corners[index]) for index in range(6))
    return edges


# Hexes to find the border of, and how many separate lines it has
AREAS = {
    "nothing": ([], 0),
    "one hex": ([HexCoord(-1, 3)], 1),
    "two hexes": ([HexCoord(-1, 3), HexCoord(-2, 3)], 1),
    "planet": (PLANET, 1),
    "filled circle": (get_hexes_in_radius(HexCoord(-2, 1), 2), 1),
    "ring with a hole": (get_ring(HexCoord(-2, 1), 1), 2),
    "separate hexes": ([HexCoord(-4, 0), HexCoord(-4, 4), HexCoord(0, 4)], 3),
    "hexes joined by an edge between them": ([HexCoord(-1, 3), HexCoord(-2, 5)], 2),
    "edge of the board": ([HexCoord(5, 0), HexCoord(5, -1), HexCoord(4, 1)], 1),
    "whole board": (HEXES, 1),
}


@pytest.mark.parametrize("layout", [LAYOUT, FLAT_LAYOUT])
@pytest.mark.parametrize("coords, line_count", AREAS.values(), ids=AREAS)
class TestBorders:
    @pytest.fixture
    def board(self, layout: HexLayout) -> HexBoard:
        return HexBoard(layout, HEXES, [("planet", PLANET)])

    @pytest.fixture
    def places(self, board: HexBoard, coords: list[HexCoord]) -> list[BoardPlace]:
        return list(dict.fromkeys(board.get_place(coord) for coord in coords))

    def test_border_is_every_edge_that_only_one_hex_has(
            self, board: HexBoard, layout: HexLayout, places: list[BoardPlace],
            line_count: int) -> None:
        border = board.get_border(places)
        counts = count_hex_edges(layout, get_hexes(places))
        assert sorted(get_edges(border), key=sorted) == sorted(
            (edge for edge, count in counts.items() if count == 1), key=sorted)
        assert len(border) == line_count
        assert all(line[0] == line[-1] for line in border)

    def test_hex_outlines_have_every_edge(self, board: HexBoard, layout: HexLayout,
                                          places: list[BoardPlace], line_count: int) -> None:
        outlines = board.get_hex_outlines(places)
        assert set(get_edges(outlines)) == set(count_hex_edges(layout, get_hexes(places)))


# --- Searching ---

@pytest.mark.parametrize("start", [HexCoord(0, 0), HexCoord(2, 0), HexCoord(-3, 0),
                                   HexCoord(5, -5)])
@pytest.mark.parametrize("allowance", [1, 3, 6])
def test_searching_places_matches_searching_every_hex(board: HexBoard, start: HexCoord,
                                                      allowance: int) -> None:
    """
    On a board where moves end at groups, it makes no difference that a group is
    a single step across.
    """
    def get_neighbors(place: BoardPlace) -> tuple[BoardPlace, ...]:
        return place.neighbors

    def get_hex_cost(coord: HexCoord) -> float | None:
        return None if board.get_place(coord) is None else 1.0

    def get_place_cost(place: BoardPlace) -> float:
        return 1.0

    def is_planet(place: BoardPlace) -> bool:
        return place.kind == "planet"

    def is_in_planet(coord: HexCoord) -> bool:
        return is_planet(board.get_place(coord))

    def allow_any(node: object) -> bool:
        return True

    start_place = board.get_place(start)
    by_place = find_reachable([start_place], allowance, get_neighbors, get_place_cost,
                              allow_any, is_planet)
    by_hex = find_reachable(start_place.hexes, allowance, HexCoord.get_neighbors, get_hex_cost,
                            allow_any, is_in_planet)
    expected: dict[BoardPlace, float] = {}
    for coord in by_hex.destinations:
        place = board.get_place(coord)
        expected[place] = min(by_hex.get_cost(coord), expected.get(place, allowance))
    assert {place: by_place.get_cost(place) for place in by_place.destinations} == expected


# --- Pieces ---

class TestPlacement:
    def test_piece_is_listed_while_it_is_set_up(self, board: HexBoard) -> None:
        piece = Piece(board, HexCoord(0, 0))
        place = piece.placement.place
        assert place.pieces == ()
        piece.set_up()
        assert place.pieces == (piece,)
        piece.tear_down()
        assert place.pieces == ()

    def test_any_number_of_pieces_can_share_a_place(self, board: HexBoard) -> None:
        pieces = [Piece(board, coord) for coord in PLANET]
        for piece in pieces:
            piece.set_up()
        assert board.get_place(HexCoord(2, 0)).pieces == tuple(pieces)

    def test_moving_changes_the_place_and_the_transform(self, board: HexBoard) -> None:
        piece = Piece(board, HexCoord(0, 0))
        piece.set_up()
        start, destination = piece.placement.place, board.get_place(HexCoord(1, 2))

        piece.placement.move_to(destination)

        assert piece.placement.place is destination
        assert start.pieces == ()
        assert destination.pieces == (piece,)
        assert piece.root_transform.position == LAYOUT.hex_to_point(HexCoord(1, 2))

    def test_moving_before_set_up_lists_it_only_at_the_end(self, board: HexBoard) -> None:
        piece = Piece(board, HexCoord(0, 0))
        start, destination = piece.placement.place, board.get_place(HexCoord(1, 2))
        piece.placement.move_to(destination)
        assert destination.pieces == ()
        piece.set_up()
        assert start.pieces == ()
        assert destination.pieces == (piece,)

    def test_offset_applies_until_the_piece_moves(self, board: HexBoard) -> None:
        piece = Piece(board, HexCoord(0, 0))
        piece.placement.offset = Vec2(0.25, -0.5)
        assert piece.root_transform.position == Vec2(0.25, -0.5)
        piece.placement.move_to(board.get_place(HexCoord(0, 1)))
        assert piece.root_transform.position == LAYOUT.hex_to_point(HexCoord(0, 1))

    def test_piece_is_placed_through_the_boards_transform(self, board: HexBoard) -> None:
        board.root_transform.position = Vec2(10.0, 20.0)
        assert Piece(board, HexCoord(0, 0)).root_transform.position == Vec2(10.0, 20.0)
