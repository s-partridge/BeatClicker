"""Tests for TurnSequencer."""

import pytest

from beatclicker.engine.turn_sequencer import TurnPhase, TurnSequencer

MOVE = TurnPhase("move")
BUILD = TurnPhase("build")
PRODUCE = TurnPhase("produce", has_turns=False)


def record_steps(sequencer: TurnSequencer[str], count: int) -> list[tuple[int, str, str | None]]:
    """Record the round, the phase, and whose turn it is, while advancing."""
    steps = []
    for _ in range(count):
        steps.append((sequencer.round_number, sequencer.phase.name, sequencer.current))
        sequencer.advance()
    return steps


# --- Turns ---

class TestTurns:
    def test_starts_with_the_first_participant(self) -> None:
        sequencer = TurnSequencer(["red", "blue"])
        assert sequencer.current == "red"
        assert sequencer.round_number == 1

    def test_round_ends_after_everyone_has_had_a_turn(self) -> None:
        steps = record_steps(TurnSequencer(["red", "blue", "green"]), 7)
        assert [(current, round_number) for round_number, _, current in steps] == [
            ("red", 1), ("blue", 1), ("green", 1), ("red", 2), ("blue", 2), ("green", 2),
            ("red", 3)]

    def test_single_participant_has_every_turn(self) -> None:
        sequencer = TurnSequencer(["red"])
        sequencer.advance()
        assert (sequencer.current, sequencer.round_number) == ("red", 2)

    def test_needs_a_participant(self) -> None:
        with pytest.raises(ValueError):
            TurnSequencer([])


# --- Phases ---

class TestPhases:
    def test_everyone_has_a_turn_in_each_phase(self) -> None:
        assert record_steps(TurnSequencer(["red", "blue"], [MOVE, BUILD]), 5) == [
            (1, "move", "red"), (1, "move", "blue"),
            (1, "build", "red"), (1, "build", "blue"),
            (2, "move", "red")]

    def test_nobody_acts_in_a_phase_without_turns(self) -> None:
        assert record_steps(TurnSequencer(["red", "blue"], [MOVE, PRODUCE]), 4) == [
            (1, "move", "red"), (1, "move", "blue"), (1, "produce", None), (2, "move", "red")]

    def test_phases_without_turns_can_be_anywhere(self) -> None:
        assert record_steps(TurnSequencer(["red", "blue"], [PRODUCE, MOVE, PRODUCE, BUILD]), 7) == [
            (1, "produce", None), (1, "move", "red"), (1, "move", "blue"), (1, "produce", None),
            (1, "build", "red"), (1, "build", "blue"), (2, "produce", None)]

    def test_needs_a_phase(self) -> None:
        with pytest.raises(ValueError):
            TurnSequencer(["red"], [])
