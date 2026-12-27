"""Tests for HexBoard and HexPlacementComponent."""

import pytest

from beatclicker.engine.components.hex_placement_component import HexPlacementComponent
from beatclicker.engine.hex import HexCoord, HexLayout, HexOrientation, get_hexes_in_radius
from beatclicker.engine.hex_board import HexBoard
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

    def test_place_at_a_point_follows_the_boards_transform(self, board: HexBoard) -> None:
        board.root_transform.position = Vec2(100.0, 50.0)
        board.root_transform.rotation = 0.5
        point = board.root_transform.local_to_world.transform_point(
            LAYOUT.hex_to_point(HexCoord(-3, 0)))
        assert board.get_place_at(point).kind == "asteroid"
        assert board.get_place_at(Vec2(0.0, 0.0)) is None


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
