"""
Where a piece is on a hex board.

Classes:
    HexPlacementComponent: Component that keeps a piece in a place on a board
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from beatclicker.engine.component import Component
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.object_state import ObjectState

if TYPE_CHECKING:
    from beatclicker.engine.entity import Entity
    from beatclicker.engine.hex_board import BoardPlace, HexBoard


class HexPlacementComponent(Component):
    """
    Component that keeps a piece in a place on a board.

    The component decides where the piece is. It moves the piece's transform to
    match, and keeps the piece listed in its place, so that the game can find
    out what is there. The place lists the piece only while the component is set
    up, so a piece that is torn down does not stay behind on the board.

    The transform is updated when the piece moves. It does not follow the board
    if the board itself moves later.

    Instance Variables
    ==================

    :ivar _piece: The piece, as the board should list it
    :vartype _piece: Entity
    :ivar _transform: The piece's transform
    :vartype _transform: TransformComponent
    :ivar _board: The board the piece is on
    :vartype _board: HexBoard
    :ivar _place: Where the piece is
    :vartype _place: BoardPlace
    :ivar _offset: Where the piece sits, from the middle of its place
    :vartype _offset: Vec2
    """

    def __init__(self, piece: Entity, transform: TransformComponent, board: HexBoard,
                 place: BoardPlace) -> None:
        """
        Initialize the component.

        :param piece: The piece, as the board should list it
        :type piece: Entity
        :param transform: The piece's transform
        :type transform: TransformComponent
        :param board: The board the piece is on
        :type board: HexBoard
        :param place: Where the piece starts
        :type place: BoardPlace
        """
        super().__init__()
        self._piece: Entity = piece
        self._transform: TransformComponent = transform
        self._board: HexBoard = board
        self._place: BoardPlace = place
        self._offset: Vec2 = Vec2()
        self._update_transform()

    @property
    def place(self) -> BoardPlace:
        """
        Get where the piece is.

        :returns: The place
        :rtype: BoardPlace
        """
        return self._place

    @property
    def offset(self) -> Vec2:
        """
        Get or set where the piece sits, from the middle of its place.

        Use this to spread out pieces that share a place. In the board's local
        units.

        :returns: The offset
        :rtype: Vec2
        """
        return self._offset

    @offset.setter
    def offset(self, offset: Vec2) -> None:
        self._offset = offset
        self._update_transform()

    def move_to(self, place: BoardPlace) -> None:
        """
        Move the piece to the middle of another place.

        :param place: The place
        :type place: BoardPlace
        """
        if self.state is ObjectState.READY:
            self._place.remove_piece(self._piece)
            place.add_piece(self._piece)
        self._place = place
        self._offset = Vec2()
        self._update_transform()

    def _on_set_up(self) -> None:
        """
        List the piece in its place.
        """
        super()._on_set_up()
        self._place.add_piece(self._piece)

    def _on_tear_down(self) -> None:
        """
        Take the piece off the board.
        """
        self._place.remove_piece(self._piece)
        super()._on_tear_down()

    def _update_transform(self) -> None:
        """
        Move the piece's transform to where the piece is.
        """
        local_to_world = self._board.root_transform.local_to_world
        self._transform.position = local_to_world.transform_point(
            self._place.position + self._offset)
