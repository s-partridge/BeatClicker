"""Tests for TurnSequencer."""

import pytest

from beatclicker.engine.turn_sequencer import TurnPhase, TurnSequencer

MOVE = TurnPhase("move")
BUILD = TurnPhase("build")
PRODUCE = TurnPhase("produce", has_turns=False)

# Phases whose turns go around until everyone has passed
SINGLE = TurnPhase("single", actions_per_turn=1)
DOUBLE = TurnPhase("double", actions_per_turn=2)


def record_steps(sequencer: TurnSequencer[str], count: int) -> list[tuple[int, str, str | None]]:
    """Record the round, the phase, and whose turn it is, while passing every turn."""
    steps = []
    for _ in range(count):
        steps.append((sequencer.round_number, sequencer.phase.name, sequencer.current))
        if sequencer.phase.has_turns:
            sequencer.pass_turn()
        else:
            sequencer.end_phase()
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
        sequencer.pass_turn()
        assert (sequencer.current, sequencer.round_number) == ("red", 2)

    def test_first_participant_can_change_every_round(self) -> None:
        """Whoever goes first does so in every phase of the round."""
        sequencer = TurnSequencer(["red", "blue", "green"], [MOVE, BUILD], rotates_first=True)
        turns = [current for _, _, current in record_steps(sequencer, 24)]
        rounds = [turns[start:start + 6] for start in range(0, 24, 6)]
        assert rounds == [["red", "blue", "green"] * 2, ["blue", "green", "red"] * 2,
                          ["green", "red", "blue"] * 2, ["red", "blue", "green"] * 2]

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

    def test_phase_without_turns_can_only_be_ended(self) -> None:
        sequencer = TurnSequencer(["red"], [PRODUCE, MOVE])
        assert sequencer.actions_left == 0
        for function in (sequencer.record_action, sequencer.end_turn, sequencer.pass_turn):
            with pytest.raises(RuntimeError):
                function()
        sequencer.end_phase()
        assert sequencer.phase is MOVE

    def test_phase_with_turns_cannot_be_ended(self) -> None:
        with pytest.raises(RuntimeError):
            TurnSequencer(["red"], [MOVE]).end_phase()


# --- Actions ---

class TestActions:
    def test_turns_go_around_until_everyone_has_passed(self) -> None:
        sequencer = TurnSequencer(["red", "blue", "green"], [SINGLE, BUILD])
        turns = []
        for has_passed in (False, True, False, False, True, True):
            turns.append(sequencer.current)
            if has_passed:
                sequencer.pass_turn()
            else:
                sequencer.record_action()
                sequencer.end_turn()
        assert turns == ["red", "blue", "green", "red", "green", "red"]
        assert (sequencer.phase, sequencer.current) == (BUILD, "red")

    def test_actions_are_counted_in_each_turn(self) -> None:
        sequencer = TurnSequencer(["red", "blue"], [DOUBLE])
        assert (sequencer.actions_left, sequencer.has_acted) == (2, False)
        sequencer.record_action()
        assert (sequencer.actions_left, sequencer.has_acted) == (1, True)
        sequencer.record_action()
        assert sequencer.actions_left == 0
        with pytest.raises(RuntimeError):
            sequencer.record_action()
        assert sequencer.current == "red"
        sequencer.end_turn()
        assert (sequencer.current, sequencer.actions_left, sequencer.has_acted) == (
            "blue", 2, False)

    def test_last_participant_has_no_limit(self) -> None:
        sequencer = TurnSequencer(["red", "blue"], [SINGLE, BUILD])
        sequencer.pass_turn()
        for _ in range(5):
            assert sequencer.actions_left is None
            sequencer.record_action()
        # Ending the turn does not end the phase, because blue has not passed
        sequencer.end_turn()
        assert (sequencer.phase, sequencer.current, sequencer.has_acted) == (
            SINGLE, "blue", False)
        sequencer.pass_turn()
        assert sequencer.phase is BUILD

    def test_ending_a_turn_without_a_limit_is_the_same_as_passing(self) -> None:
        sequencer = TurnSequencer(["red", "blue"], [BUILD, SINGLE])
        assert sequencer.actions_left is None
        sequencer.record_action()
        sequencer.end_turn()
        assert (sequencer.phase, sequencer.current) == (BUILD, "blue")
        sequencer.end_turn()
        assert (sequencer.phase, sequencer.current) == (SINGLE, "red")

    def test_everyone_is_back_in_the_next_phase(self) -> None:
        sequencer = TurnSequencer(["red", "blue"], [SINGLE])
        sequencer.pass_turn()
        sequencer.pass_turn()
        assert (sequencer.round_number, sequencer.current, sequencer.actions_left) == (2, "red", 1)

    def test_turn_needs_an_action(self) -> None:
        with pytest.raises(ValueError):
            TurnPhase("empty", actions_per_turn=0)
