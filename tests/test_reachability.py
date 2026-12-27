"""Tests for finding the hexes a piece can move to."""

import pytest

from beatclicker.engine.hex import (
    HexCoord,
    ReachableHexes,
    find_reachable_hexes,
    get_hexes_in_radius,
)

START = HexCoord(0, 0)
BOARD = frozenset(get_hexes_in_radius(START, 10))


def search(allowance: float, blocked: set[HexCoord] = frozenset(),
           no_stopping: set[HexCoord] = frozenset(),
           costs: dict[HexCoord, float] | None = None) -> ReachableHexes:
    """Search a radius-10 board where every hex costs 1 unless given otherwise."""
    def get_entry_cost(coord: HexCoord) -> float | None:
        if coord not in BOARD or coord in blocked:
            return None
        return (costs or {}).get(coord, 1.0)

    def can_stop(coord: HexCoord) -> bool:
        return coord not in no_stopping

    return find_reachable_hexes(START, allowance, get_entry_cost, can_stop)


def assert_valid_path(path: list[HexCoord], destination: HexCoord) -> None:
    """Assert that a path is unbroken, from beside the start to the destination."""
    assert path[-1] == destination
    for before, after in zip([START, *path], path):
        assert before.distance_to(after) == 1


# --- Open space ---

@pytest.mark.parametrize("allowance", [0, 1, 3, 8])
def test_open_space_reaches_every_hex_within_the_allowance(allowance: int) -> None:
    result = search(allowance)
    assert result.destinations == set(get_hexes_in_radius(START, allowance)) - {START}


def test_costs_and_paths_in_open_space_match_distance() -> None:
    result = search(4)
    for destination in result.destinations:
        distance = START.distance_to(destination)
        assert result.get_cost(destination) == distance
        path = result.get_path(destination)
        assert len(path) == distance
        assert_valid_path(path, destination)


def test_search_stops_at_the_edge_of_the_board() -> None:
    assert search(50).destinations == BOARD - {START}


# --- Blocking and passing through ---

def test_blocked_hex_is_not_reached() -> None:
    blocked = HexCoord(1, 0)
    assert blocked not in search(3, blocked={blocked}).destinations


def test_path_goes_around_blocked_hexes() -> None:
    """
    Three blocked hexes in the way turn a distance of 2 into a path of 5, such
    as (0, -1), (1, -2), (2, -2), (2, -1), (2, 0).
    """
    blocked = {HexCoord(1, 0), HexCoord(1, -1), HexCoord(0, 1)}
    destination = HexCoord(2, 0)
    assert destination not in search(4, blocked=blocked).destinations
    result = search(5, blocked=blocked)
    assert result.get_cost(destination) == 5
    path = result.get_path(destination)
    assert_valid_path(path, destination)
    assert not blocked & set(path)


def test_surrounded_piece_cannot_move() -> None:
    assert search(8, blocked=set(START.get_neighbors())).destinations == frozenset()


def test_can_pass_through_a_hex_without_stopping_on_it() -> None:
    """The only way out is through a hex that a move cannot end on."""
    gate = HexCoord(1, 0)
    blocked = set(START.get_neighbors()) - {gate}
    result = search(2, blocked=blocked, no_stopping={gate})
    assert gate not in result.destinations
    assert result.get_path(HexCoord(2, 0)) == [gate, HexCoord(2, 0)]


# --- Costs ---

def test_cheaper_path_is_preferred_to_a_shorter_one() -> None:
    """Going straight through costs 6, and going around costs 3."""
    result = search(6, costs={HexCoord(1, 0): 5.0, HexCoord(1, -1): 1.0})
    destination = HexCoord(2, 0)
    assert result.get_cost(destination) == 3
    assert HexCoord(1, 0) not in result.get_path(destination)


def test_hex_that_costs_more_than_the_allowance_is_not_reached() -> None:
    assert HexCoord(1, 0) not in search(3, costs={HexCoord(1, 0): 4.0}).destinations


def test_negative_cost_is_rejected() -> None:
    with pytest.raises(ValueError):
        search(3, costs={HexCoord(1, 0): -1.0})


# --- Asking about other hexes ---

@pytest.mark.parametrize("coord", [START, HexCoord(5, 0), HexCoord(1, 0)])
def test_only_destinations_have_costs_and_paths(coord: HexCoord) -> None:
    """The start, a hex out of reach, and one that can only be passed through."""
    result = search(2, no_stopping={HexCoord(1, 0)})
    with pytest.raises(KeyError):
        result.get_cost(coord)
    with pytest.raises(KeyError):
        result.get_path(coord)
