"""Tests for TurnSequencer."""

import pytest

from beatclicker.engine import engine
from beatclicker.engine.turn_sequencer import TURN_CHANGED_CHANNEL, TurnSequencer


# --- TurnSequencer ---

class TestTurnSequencer:
    def test_starts_with_the_first_participant(self) -> None:
        sequencer = TurnSequencer(["red", "blue"])
        assert sequencer.current == "red"
        assert sequencer.round_number == 1

    def test_round_ends_after_everyone_has_had_a_turn(self) -> None:
        sequencer = TurnSequencer(["red", "blue", "green"])
        turns = []
        for _ in range(7):
            turns.append((sequencer.current, sequencer.round_number))
            sequencer.end_turn()
        assert turns == [("red", 1), ("blue", 1), ("green", 1),
                         ("red", 2), ("blue", 2), ("green", 2), ("red", 3)]

    def test_next_is_whoever_becomes_current(self) -> None:
        sequencer = TurnSequencer(["red", "blue", "green"])
        for _ in range(4):
            expected = sequencer.next
            sequencer.end_turn()
            assert sequencer.current == expected

    def test_single_participant_has_every_turn(self) -> None:
        sequencer = TurnSequencer(["red"])
        sequencer.end_turn()
        assert (sequencer.current, sequencer.round_number) == ("red", 2)

    def test_needs_a_participant(self) -> None:
        with pytest.raises(ValueError):
            TurnSequencer([])

    def test_publishes_after_the_turn_has_changed(self) -> None:
        sequencer = TurnSequencer(["red", "blue"])
        seen = []

        def on_turn_changed() -> None:
            seen.append(sequencer.current)

        subscription = engine.event_dispatcher.subscribe(TURN_CHANGED_CHANNEL, on_turn_changed)
        sequencer.set_up()
        assert seen == []
        sequencer.end_turn()
        sequencer.end_turn()
        sequencer.tear_down()
        engine.event_dispatcher.unsubscribe(TURN_CHANGED_CHANNEL, subscription)
        assert seen == ["blue", "red"]
