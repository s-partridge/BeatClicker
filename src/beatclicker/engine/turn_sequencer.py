"""
Turn order for turn-based games.

Classes:
    TurnSequencer: Entity that tracks whose turn it is
"""

from __future__ import annotations

from typing import Generic, Sequence, TypeVar

from beatclicker.engine.components.broadcaster import Broadcaster
from beatclicker.engine.entity import Entity

# Channel a change of turn is published on, with no arguments
TURN_CHANGED_CHANNEL = "turn_changed"

ParticipantType = TypeVar("ParticipantType")


class TurnSequencer(Entity, Generic[ParticipantType]):
    """
    Entity that tracks whose turn it is.

    Participants take turns in a fixed order. A round is one turn for each of
    them. What a participant is, and what can happen in a turn, is up to the
    game.

    The first participant's turn has begun when the sequencer is created. Each
    later change of turn is published on TURN_CHANGED_CHANNEL, after the
    sequencer has moved on.

    Instance Variables
    ==================

    :ivar _participants: Who takes turns, in order
    :vartype _participants: tuple[ParticipantType, ...]
    :ivar _index: Whose turn it is, as an index into the participants
    :vartype _index: int
    :ivar _round_number: The current round, counted from 1
    :vartype _round_number: int
    :ivar _broadcaster: Publishes changes, None before set up
    :vartype _broadcaster: Broadcaster or None
    """

    def __init__(self, participants: Sequence[ParticipantType], name: str | None = None) -> None:
        """
        Initialize the sequencer at the first participant's turn in round 1.

        :param participants: Who takes turns, in order
        :type participants: Sequence[ParticipantType]
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :raises ValueError: If there are no participants
        """
        super().__init__(name=name)
        if not participants:
            raise ValueError("A TurnSequencer needs at least one participant")
        self._participants: tuple[ParticipantType, ...] = tuple(participants)
        self._index: int = 0
        self._round_number: int = 1
        self._broadcaster: Broadcaster | None = None

    @property
    def participants(self) -> tuple[ParticipantType, ...]:
        """
        Get everyone who takes turns.

        :returns: The participants, in turn order
        :rtype: tuple[ParticipantType, ...]
        """
        return self._participants

    @property
    def current(self) -> ParticipantType:
        """
        Get whose turn it is.

        :returns: The participant
        :rtype: ParticipantType
        """
        return self._participants[self._index]

    @property
    def next(self) -> ParticipantType:
        """
        Get whose turn comes after the current one.

        Use this to get things ready for the next turn before ending this one,
        so that they are ready when the change is published.

        :returns: The participant
        :rtype: ParticipantType
        """
        return self._participants[(self._index + 1) % len(self._participants)]

    @property
    def round_number(self) -> int:
        """
        Get the current round.

        :returns: The round, counted from 1
        :rtype: int
        """
        return self._round_number

    def end_turn(self) -> None:
        """
        End the current turn and begin the next one.
        """
        self._index = (self._index + 1) % len(self._participants)
        if self._index == 0:
            self._round_number += 1
        if self._broadcaster is not None:
            self._broadcaster.publish(TURN_CHANGED_CHANNEL)

    def _on_set_up(self) -> None:
        """
        Create the broadcaster.
        """
        super()._on_set_up()
        from beatclicker.engine import engine
        self._broadcaster = Broadcaster(engine.event_dispatcher)
        self.add_component(self._broadcaster)

    def _on_tear_down(self) -> None:
        """
        Stop publishing.
        """
        self._broadcaster = None
        super()._on_tear_down()
