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
    :ivar has_turns: Whether participants take turns in it. If not, it is for
                     things that happen by themselves, and nobody acts.
    :vartype has_turns: bool
    :ivar actions_per_turn: How many actions a turn has. Turns then go around
                            until every participant has passed. If None, there is
                            no limit, and each participant has one turn.
    :vartype actions_per_turn: int or None
    """

    name: str
    has_turns: bool = True
    actions_per_turn: int | None = None

    def __post_init__(self) -> None:
        """
        Check the number of actions.

        :raises ValueError: If a turn would have no actions
        """
        if self.actions_per_turn is not None and self.actions_per_turn < 1:
            raise ValueError(f"A turn needs at least one action, got {self.actions_per_turn}")


# The only phase of a game that does not divide its rounds
_WHOLE_ROUND = TurnPhase("round")


class TurnSequencer(Entity, Generic[ParticipantType]):
    """
    Entity that tracks the round, the phase, and whose turn it is.

    A round has one or more phases, always in the same order. In each phase,
    participants take turns in a fixed order, unless the phase has no turns. What
    a participant is, and what can happen in a phase, is up to the game.

    The first participant can change every round. The others keep their order, so
    with three of them, the second round goes second, third, first.

    A phase can limit how many actions a turn has. The game says when an action
    has happened, because only the game knows what an action is. A turn never ends
    by itself, even with no actions left.

    The sequencer only keeps track. It does not announce when something changes,
    because a game usually has to get things ready first.

    Instance Variables
    ==================

    :ivar _participants: Who takes turns, in order
    :vartype _participants: tuple[ParticipantType, ...]
    :ivar _phases: The phases of a round, in order
    :vartype _phases: tuple[TurnPhase, ...]
    :ivar _rotates_first: Whether a different participant goes first each round
    :vartype _rotates_first: bool
    :ivar _turn_index: Whose turn it is, as an index into the participants. It has
                       no meaning during a phase without turns.
    :vartype _turn_index: int
    :ivar _phase_index: The current phase, as an index into the phases
    :vartype _phase_index: int
    :ivar _round_number: The current round, counted from 1
    :vartype _round_number: int
    :ivar _actions_taken: How many actions the current turn has used
    :vartype _actions_taken: int
    :ivar _passed: Who is done with the current phase, as indices into the
                   participants
    :vartype _passed: set[int]
    """

    def __init__(self, participants: Sequence[ParticipantType],
                 phases: Sequence[TurnPhase] = (_WHOLE_ROUND,), rotates_first: bool = False,
                 name: str | None = None) -> None:
        """
        Initialize the sequencer at the start of the first phase of round 1.

        :param participants: Who takes turns, in the order of the first round
        :type participants: Sequence[ParticipantType]
        :param phases: The phases of a round, in order. Defaults to a single one
                       with turns.
        :type phases: Sequence[TurnPhase]
        :param rotates_first: Whether a different participant goes first each
                              round. Defaults to False.
        :type rotates_first: bool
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
        self._rotates_first: bool = rotates_first
        self._turn_index: int = 0
        self._phase_index: int = 0
        self._round_number: int = 1
        self._actions_taken: int = 0
        self._passed: set[int] = set()

    @property
    def participants(self) -> tuple[ParticipantType, ...]:
        """
        Get everyone who takes turns.

        :returns: The participants, in the order of the first round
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

    @property
    def actions_left(self) -> int | None:
        """
        Get how many more actions the current turn has.

        The last participant who has not passed has no limit, because nobody is
        waiting for a turn.

        :returns: The number of actions, or None if there is no limit. 0 during a
                  phase without turns.
        :rtype: int or None
        """
        if not self.phase.has_turns:
            return 0
        is_last = len(self._passed) == len(self._participants) - 1
        if self.phase.actions_per_turn is None or is_last:
            return None
        return self.phase.actions_per_turn - self._actions_taken

    @property
    def has_acted(self) -> bool:
        """
        Get whether the current turn has used any actions.

        :returns: True if it has
        :rtype: bool
        """
        return self._actions_taken > 0

    def record_action(self) -> None:
        """
        Count one action toward the current turn.

        :raises RuntimeError: If the turn has no actions left, or it is nobody's
                              turn
        """
        if self.actions_left == 0:
            raise RuntimeError("There are no actions left to record")
        self._actions_taken += 1

    def end_turn(self) -> None:
        """
        Move on to the next participant who has not passed.

        In a phase without a limit on actions, each participant has one turn, so
        ending it is the same as passing.

        :raises RuntimeError: If it is nobody's turn
        """
        if self.phase.actions_per_turn is None:
            self.pass_turn()
        else:
            self._start_next_turn()

    def pass_turn(self) -> None:
        """
        End the current turn, and give its participant no more in this phase.

        The next phase begins once everyone has passed.

        :raises RuntimeError: If it is nobody's turn
        """
        if not self.phase.has_turns:
            raise RuntimeError(f"Nobody has a turn in the {self.phase.name} phase")
        self._passed.add(self._turn_index)
        if len(self._passed) == len(self._participants):
            self._start_next_phase()
        else:
            self._start_next_turn()

    def end_phase(self) -> None:
        """
        Move on from a phase without turns.

        :raises RuntimeError: If the phase has turns. It ends once everyone has
                              passed.
        """
        if self.phase.has_turns:
            raise RuntimeError(f"The {self.phase.name} phase ends once everyone has passed")
        self._start_next_phase()

    def _start_next_turn(self) -> None:
        """
        Go to the next participant who has not passed. There must be one.
        """
        self._actions_taken = 0
        self._turn_index = (self._turn_index + 1) % len(self._participants)
        while self._turn_index in self._passed:
            self._turn_index = (self._turn_index + 1) % len(self._participants)

    def _start_next_phase(self) -> None:
        """
        Go to the next phase, or to a new round after the last one.
        """
        self._phase_index = (self._phase_index + 1) % len(self._phases)
        if self._phase_index == 0:
            self._round_number += 1
        self._turn_index = ((self._round_number - 1) % len(self._participants)
                            if self._rotates_first else 0)
        self._actions_taken = 0
        self._passed.clear()
