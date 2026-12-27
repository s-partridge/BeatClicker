"""
Search for the hexes that a piece can move to.

The search knows nothing about pieces or boards. The game supplies its rules as
functions of a hex.

Classes:
    ReachableHexes: Where a piece can go, and how it gets there

Functions:
    find_reachable_hexes: Find every hex within a movement allowance
"""

from __future__ import annotations

import heapq
from itertools import count
from typing import Callable, Collection

from beatclicker.engine.hex.hex_coord import HexCoord


class ReachableHexes:
    """
    Where a piece can go, and how it gets there.

    Instance Variables
    ==================

    :ivar starts: The hexes the piece can set off from
    :vartype starts: frozenset[HexCoord]
    :ivar destinations: The hexes it can stop on. Never includes a start.
    :vartype destinations: frozenset[HexCoord]
    :ivar _costs: Lowest cost to reach each hex, including hexes that can only
                  be passed through
    :vartype _costs: dict[HexCoord, float]
    :ivar _previous: The hex before each one on its cheapest path
    :vartype _previous: dict[HexCoord, HexCoord]
    """

    def __init__(self, starts: frozenset[HexCoord], destinations: frozenset[HexCoord],
                 costs: dict[HexCoord, float], previous: dict[HexCoord, HexCoord]) -> None:
        """
        Initialize the result of a search. Use find_reachable_hexes() instead.

        :param starts: The hexes the piece can set off from
        :type starts: frozenset[HexCoord]
        :param destinations: The hexes it can stop on
        :type destinations: frozenset[HexCoord]
        :param costs: Lowest cost to reach each hex
        :type costs: dict[HexCoord, float]
        :param previous: The hex before each one on its cheapest path
        :type previous: dict[HexCoord, HexCoord]
        """
        self.starts: frozenset[HexCoord] = starts
        self.destinations: frozenset[HexCoord] = destinations
        self._costs: dict[HexCoord, float] = costs
        self._previous: dict[HexCoord, HexCoord] = previous

    def get_cost(self, destination: HexCoord) -> float:
        """
        Get the cost of moving to a destination.

        :param destination: One of the destinations
        :type destination: HexCoord
        :returns: The cost of the cheapest path
        :rtype: float
        :raises KeyError: If the piece cannot stop there
        """
        self._check_destination(destination)
        return self._costs[destination]

    def get_path(self, destination: HexCoord) -> list[HexCoord]:
        """
        Get the cheapest path to a destination.

        :param destination: One of the destinations
        :type destination: HexCoord
        :returns: Each hex along the way, from the first after the start to the
                  destination
        :rtype: list[HexCoord]
        :raises KeyError: If the piece cannot stop there
        """
        self._check_destination(destination)
        path = []
        current = destination
        while current not in self.starts:
            path.append(current)
            current = self._previous[current]
        return path[::-1]

    def _check_destination(self, coord: HexCoord) -> None:
        """
        Check that a hex is a destination.

        :param coord: The hex
        :type coord: HexCoord
        :raises KeyError: If it is not
        """
        if coord not in self.destinations:
            raise KeyError(f"{coord} is not a destination")


def find_reachable_hexes(starts: Collection[HexCoord], allowance: float,
                         get_entry_cost: Callable[[HexCoord], float | None],
                         can_stop: Callable[[HexCoord], bool],
                         must_stop: Callable[[HexCoord], bool] | None = None,
                         start_cost: float = 0.0) -> ReachableHexes:
    """
    Find every hex that can be reached within a movement allowance.

    Each function is called at most once for each hex within reach or next to
    it. The number of hexes grows with the square of the allowance, so this is
    meant to run when a piece is selected, not every frame.

    :param starts: The hexes to move from. A piece on a place that covers
                   several hexes can leave from any of them.
    :type starts: Collection[HexCoord]
    :param allowance: The highest total cost of a move
    :type allowance: float
    :param get_entry_cost: Returns the cost of moving onto a hex from any
                           neighbor, or None if it cannot be entered. Must
                           return None for hexes that are not on the board.
    :type get_entry_cost: Callable[[HexCoord], float or None]
    :param can_stop: Returns whether a move can end on a hex that can be entered
    :type can_stop: Callable[[HexCoord], bool]
    :param must_stop: Returns whether entering a hex ends the move. Defaults to
                      None, for a board with no such hexes.
    :type must_stop: Callable[[HexCoord], bool] or None
    :param start_cost: Cost of setting off, added to every move. Defaults to 0.
    :type start_cost: float
    :returns: The hexes that can be reached
    :rtype: ReachableHexes
    :raises ValueError: If a cost is negative
    """
    if start_cost < 0.0:
        raise ValueError(f"Cost to set off is negative: {start_cost}")
    costs = {start: start_cost for start in starts}
    previous: dict[HexCoord, HexCoord] = {}
    entry_costs: dict[HexCoord, float | None] = {}

    # Always continue from the cheapest hex found so far. Nothing found later
    # can then be a cheaper way to it, so each hex is finished once. The order
    # number breaks ties, because hexes themselves cannot be compared.
    order = count()
    pending = [(start_cost, next(order), start) for start in starts]
    finished = set()
    while pending:
        cost, _, current = heapq.heappop(pending)
        if current in finished:
            continue
        finished.add(current)
        if must_stop is not None and current not in starts and must_stop(current):
            continue

        for neighbor in current.get_neighbors():
            if neighbor in finished:
                continue
            if neighbor not in entry_costs:
                entry_costs[neighbor] = get_entry_cost(neighbor)
            entry_cost = entry_costs[neighbor]
            if entry_cost is None:
                continue
            if entry_cost < 0.0:
                raise ValueError(f"Cost to enter {neighbor} is negative: {entry_cost}")

            new_cost = cost + entry_cost
            if new_cost <= allowance and new_cost < costs.get(neighbor, float("inf")):
                costs[neighbor] = new_cost
                previous[neighbor] = current
                heapq.heappush(pending, (new_cost, next(order), neighbor))

    destinations = frozenset(coord for coord in costs if coord not in starts and can_stop(coord))
    return ReachableHexes(frozenset(starts), destinations, costs, previous)
