"""Tests for FrameTimings and Chrono's frame and phase measurement."""

from typing import Any, Iterator

import pygame
import pytest

from beatclicker.engine.engine import Engine
from beatclicker.engine.entity import Entity
from beatclicker.engine.game_mode import GameMode
from beatclicker.engine.systems.chrono import Chrono
from beatclicker.engine.systems.frame_timings import FramePhase, FrameTimings


class FakeTime:
    """Time source that moves only when told to."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def fake_time() -> FakeTime:
    return FakeTime()


@pytest.fixture
def chrono(fake_time: FakeTime) -> Iterator[Chrono]:
    """An uncapped Chrono, so that ticking never waits in real time."""
    chrono = Chrono(target_fps=0, time_source=fake_time)
    chrono.set_up()
    yield chrono
    chrono.tear_down()


# --- FrameTimings ---

class TestFrameTimings:
    def test_empty_record_reports_zero(self) -> None:
        timings = FrameTimings()
        assert timings.frame_count == 0
        assert timings.fps == 0.0
        assert timings.get_average_time() == 0.0
        assert timings.get_worst_time() == 0.0

    @pytest.mark.parametrize("window", [0.0, -1.0])
    def test_rejects_non_positive_window(self, window: float) -> None:
        with pytest.raises(ValueError):
            FrameTimings(window)

    def test_fps_comes_from_frame_durations(self) -> None:
        timings = FrameTimings()
        for _ in range(4):
            timings.add_frame(0.02, {FramePhase.UPDATE: 0.001})
        assert timings.fps == pytest.approx(50.0)

    def test_average_and_worst_for_one_phase(self) -> None:
        timings = FrameTimings()
        for render_time in [0.002, 0.004, 0.009]:
            timings.add_frame(0.02, {FramePhase.UPDATE: 0.5, FramePhase.RENDER: render_time})
        assert timings.get_average_time(FramePhase.RENDER) == pytest.approx(0.005)
        assert timings.get_worst_time(FramePhase.RENDER) == pytest.approx(0.009)

    @pytest.mark.parametrize("percentile, expected", [
        (0.0, 0.001), (10.0, 0.001), (50.0, 0.005), (95.0, 0.010), (100.0, 0.010),
    ])
    def test_percentile(self, percentile: float, expected: float) -> None:
        """Ten frames taking 1 to 10 ms, recorded out of order."""
        timings = FrameTimings()
        for milliseconds in [7, 2, 10, 4, 1, 9, 3, 8, 5, 6]:
            timings.add_frame(0.02, {FramePhase.RENDER: milliseconds / 1000.0})
        assert timings.get_percentile_time(percentile) == pytest.approx(expected)

    def test_percentile_of_nothing_is_zero(self) -> None:
        assert FrameTimings().get_percentile_time(95.0) == 0.0

    @pytest.mark.parametrize("percentile", [-1.0, 101.0])
    def test_rejects_percentile_out_of_range(self, percentile: float) -> None:
        with pytest.raises(ValueError):
            FrameTimings().get_percentile_time(percentile)

    def test_phases_are_combined_within_each_frame(self) -> None:
        """The worst combined time is one frame's total, not the sum of each phase's worst."""
        timings = FrameTimings()
        timings.add_frame(0.02, {FramePhase.UPDATE: 0.001, FramePhase.RENDER: 0.008})
        timings.add_frame(0.02, {FramePhase.UPDATE: 0.005, FramePhase.RENDER: 0.002})
        phases = (FramePhase.UPDATE, FramePhase.RENDER)
        assert timings.get_worst_time(*phases) == pytest.approx(0.009)
        assert timings.get_average_time(*phases) == pytest.approx(0.008)

    def test_no_phases_means_all_of_them(self) -> None:
        timings = FrameTimings()
        timings.add_frame(0.02, {phase: 0.001 for phase in FramePhase})
        assert timings.get_average_time() == pytest.approx(0.001 * len(FramePhase))

    def test_phase_that_did_not_run_counts_as_zero(self) -> None:
        timings = FrameTimings()
        timings.add_frame(0.02, {FramePhase.UPDATE: 0.004})
        timings.add_frame(0.02, {FramePhase.UPDATE: 0.004, FramePhase.RENDER: 0.006})
        assert timings.get_average_time(FramePhase.RENDER) == pytest.approx(0.003)

    def test_old_frames_are_dropped(self) -> None:
        """Durations are exact in binary, so the window boundary is exact too."""
        timings = FrameTimings(window=1.0)
        timings.add_frame(0.25, {FramePhase.UPDATE: 0.2})
        for _ in range(4):
            timings.add_frame(0.25, {FramePhase.UPDATE: 0.1})
        assert timings.frame_count == 4
        assert timings.get_worst_time() == pytest.approx(0.1)

    def test_frame_longer_than_the_window_is_kept(self) -> None:
        timings = FrameTimings(window=1.0)
        timings.add_frame(0.25, {FramePhase.UPDATE: 0.1})
        timings.add_frame(3.0, {FramePhase.UPDATE: 2.5})
        assert timings.frame_count == 1
        assert timings.get_worst_time() == pytest.approx(2.5)

    def test_later_changes_to_the_phase_times_are_ignored(self) -> None:
        timings = FrameTimings()
        phase_times = {FramePhase.UPDATE: 0.004}
        timings.add_frame(0.02, phase_times)
        phase_times.clear()
        assert timings.get_average_time() == pytest.approx(0.004)


# --- Chrono ---

class TestChronoTiming:
    def test_tick_before_set_up_returns_zero(self) -> None:
        assert Chrono().tick() == 0.0

    def test_tick_keeps_sub_millisecond_precision(self, chrono: Chrono,
                                                  fake_time: FakeTime) -> None:
        fake_time.advance(0.0123456)
        assert chrono.tick() == pytest.approx(0.0123456)

    def test_start_up_time_is_not_recorded_as_a_frame(self, chrono: Chrono,
                                                      fake_time: FakeTime) -> None:
        fake_time.advance(5.0)
        chrono.tick()
        assert chrono.timings.frame_count == 0

    def test_waiting_counts_toward_the_frame_but_not_its_work(self, chrono: Chrono,
                                                              fake_time: FakeTime) -> None:
        chrono.tick()
        with chrono.measure(FramePhase.UPDATE):
            fake_time.advance(0.004)
        fake_time.advance(0.016)
        chrono.tick()

        assert chrono.timings.fps == pytest.approx(50.0)
        assert chrono.timings.get_average_time() == pytest.approx(0.004)

    def test_measuring_a_phase_twice_adds_up(self, chrono: Chrono,
                                             fake_time: FakeTime) -> None:
        for _ in range(2):
            with chrono.measure(FramePhase.UPDATE):
                fake_time.advance(0.003)
        chrono.tick()
        assert chrono.timings.get_average_time(FramePhase.UPDATE) == pytest.approx(0.006)

    def test_nested_phase_counts_only_toward_itself(self, chrono: Chrono,
                                                    fake_time: FakeTime) -> None:
        with chrono.measure(FramePhase.RENDER):
            fake_time.advance(0.002)
            for _ in range(2):
                with chrono.measure(FramePhase.PRESENT):
                    fake_time.advance(0.005)
            fake_time.advance(0.001)
        with chrono.measure(FramePhase.UPDATE):
            fake_time.advance(0.004)
        chrono.tick()

        timings = chrono.timings
        assert timings.get_average_time(FramePhase.RENDER) == pytest.approx(0.003)
        assert timings.get_average_time(FramePhase.PRESENT) == pytest.approx(0.010)
        assert timings.get_average_time(FramePhase.UPDATE) == pytest.approx(0.004)
        assert timings.get_average_time() == pytest.approx(0.017)

    def test_each_frame_is_measured_separately(self, chrono: Chrono,
                                               fake_time: FakeTime) -> None:
        for render_time in [0.002, 0.008]:
            with chrono.measure(FramePhase.RENDER):
                fake_time.advance(render_time)
            chrono.tick()
        assert chrono.timings.frame_count == 2
        assert chrono.timings.get_worst_time() == pytest.approx(0.008)

    def test_time_is_counted_when_the_phase_raises(self, chrono: Chrono,
                                                   fake_time: FakeTime) -> None:
        with pytest.raises(RuntimeError):
            with chrono.measure(FramePhase.UPDATE):
                fake_time.advance(0.005)
                raise RuntimeError("phase failed")
        chrono.tick()
        assert chrono.timings.get_average_time(FramePhase.UPDATE) == pytest.approx(0.005)

    def test_frame_budget_follows_the_target(self) -> None:
        assert Chrono(target_fps=50).frame_budget == pytest.approx(0.02)

    def test_uncapped_has_no_frame_budget(self) -> None:
        assert Chrono(target_fps=0).frame_budget is None


# --- Engine loop ---

class StoppingEntity(Entity):
    """Entity that shuts its engine down after a number of updates."""

    def __init__(self, engine: Engine, updates: int) -> None:
        super().__init__()
        self.engine = engine
        self.remaining = updates

    def _on_update(self, dt: float) -> None:
        self.remaining -= 1
        if self.remaining == 0:
            self.engine.shutdown()


class SteppingTime(FakeTime):
    """Time source that moves forward a millisecond each time it is read."""

    def __call__(self) -> float:
        self.advance(0.001)
        return self.now


def get_no_events() -> list[Any]:
    """Stand in for pygame.event.get, which needs a window."""
    return []


def test_engine_measures_every_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    """A frame is recorded when the next one starts, so the last is never recorded."""
    monkeypatch.setattr(pygame.event, "get", get_no_events)
    engine = Engine()
    engine.chrono = Chrono(target_fps=0, time_source=SteppingTime())
    engine.register_system(engine.chrono)
    mode = GameMode()
    mode.register_entity(StoppingEntity(engine, updates=3))
    engine.set_mode(mode)

    engine.run()

    assert engine.chrono.timings.frame_count == 2
    # Presenting is measured by the RenderSystem, which this engine does not have
    for phase in set(FramePhase) - {FramePhase.PRESENT}:
        assert engine.chrono.timings.get_average_time(phase) == pytest.approx(0.001)
