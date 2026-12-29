"""
Turn order for turn-based games.

Classes:
    TurnPhase: A part of a round
    TurnSequencer: Entity that tracks the round, the phase, and whose turn it is
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Sequence, TypeVar

from beatclicker.engine.entity import Entity

ParticipantType = TypeVar("ParticipantType")


@dataclass(frozen=True)
class TurnPhase:
    """
    A part of a round.

    :ivar name: The phase's name
    :vartype name: str
    :ivar has_turns: Whether each participant takes a turn in it. If not, it is
                     a single step in which nobody acts, for things that happen
                     by themselves.
    :vartype has_turns: bool
    """

    name: str
    has_turns: bool = True


# The only phase of a game that does not divide its rounds
_WHOLE_ROUND = TurnPhase("round")


class TurnSequencer(Entity, Generic[ParticipantType]):
    """
    Entity that tracks the round, the phase, and whose turn it is.

    A round has one or more phases, always in the same order. In each phase,
    participants take turns in a fixed order, unless the phase has no turns. What
    a participant is, and what can happen in a phase, is up to the game.

    The sequencer only keeps track. It does not announce when something changes,
    because a game usually has to get things ready first.

    Instance Variables
    ==================

    :ivar _participants: Who takes turns, in order
    :vartype _participants: tuple[ParticipantType, ...]
    :ivar _phases: The phases of a round, in order
    :vartype _phases: tuple[TurnPhase, ...]
    :ivar _turn_index: Whose turn it is, as an index into the participants. 0
                       during a phase without turns.
    :vartype _turn_index: int
    :ivar _phase_index: The current phase, as an index into the phases
    :vartype _phase_index: int
    :ivar _round_number: The current round, counted from 1
    :vartype _round_number: int
    """

    def __init__(self, participants: Sequence[ParticipantType],
                 phases: Sequence[TurnPhase] = (_WHOLE_ROUND,),
                 name: str | None = None) -> None:
        """
        Initialize the sequencer at the start of the first phase of round 1.

        :param participants: Who takes turns, in order
        :type participants: Sequence[ParticipantType]
        :param phases: The phases of a round, in order. Defaults to a single one
                       with turns.
        :type phases: Sequence[TurnPhase]
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :raises ValueError: If there are no participants or no phases
        """
        super().__init__(name=name)
        if not participants:
            raise ValueError("A TurnSequencer needs at least one participant")
        if not phases:
            raise ValueError("A TurnSequencer needs at least one phase")
        self._participants: tuple[ParticipantType, ...] = tuple(participants)
        self._phases: tuple[TurnPhase, ...] = tuple(phases)
        self._turn_index: int = 0
        self._phase_index: int = 0
        self._round_number: int = 1

    @property
    def participants(self) -> tuple[ParticipantType, ...]:
        """
        Get everyone who takes turns.

        :returns: The participants, in turn order
        :rtype: tuple[ParticipantType, ...]
        """
        return self._participants

    @property
    def current(self) -> ParticipantType | None:
        """
        Get whose turn it is.

        :returns: The participant, or None during a phase without turns
        :rtype: ParticipantType or None
        """
        return self._participants[self._turn_index] if self.phase.has_turns else None

    @property
    def phase(self) -> TurnPhase:
        """
        Get the current phase.

        :returns: The phase
        :rtype: TurnPhase
        """
        return self._phases[self._phase_index]

    @property
    def round_number(self) -> int:
        """
        Get the current round.

        :returns: The round, counted from 1
        :rtype: int
        """
        return self._round_number

    def advance(self) -> None:
        """
        Move on to the next turn.

        After the last turn of a phase, or from a phase without turns, move on to
        the next phase. After the last phase, a new round begins.
        """
        if self.phase.has_turns and self._turn_index + 1 < len(self._participants):
            self._turn_index += 1
            return

        self._turn_index = 0
        self._phase_index = (self._phase_index + 1) % len(self._phases)
        if self._phase_index == 0:
            self._round_number += 1
