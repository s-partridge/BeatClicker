"""
Search for where a piece can move to.

The search follows links between nodes. A node can be anything that knows its
neighbors, such as a BoardPlace or a HexCoord. The search knows nothing about
pieces or boards. The game supplies its rules as functions of a node.

Classes:
    Reachable: Where a piece can go, and how it gets there

Functions:
    find_reachable: Find every node within a movement allowance
"""

from __future__ import annotations

import heapq
from itertools import count
from typing import Callable, Collection, Generic, Hashable, Iterable, TypeVar

NodeType = TypeVar("NodeType", bound=Hashable)


class Reachable(Generic[NodeType]):
    """
    Where a piece can go, and how it gets there.

    Instance Variables
    ==================

    :ivar starts: The nodes the piece can set off from
    :vartype starts: frozenset[NodeType]
    :ivar destinations: The nodes it can stop on. Never includes a start.
    :vartype destinations: frozenset[NodeType]
    :ivar _costs: Lowest cost to reach each node, including nodes that can only
                  be passed through
    :vartype _costs: dict[NodeType, float]
    :ivar _previous: The node before each one on its cheapest path
    :vartype _previous: dict[NodeType, NodeType]
    """

    def __init__(self, starts: frozenset[NodeType], destinations: frozenset[NodeType],
                 costs: dict[NodeType, float], previous: dict[NodeType, NodeType]) -> None:
        """
        Initialize the result of a search. Use find_reachable() instead.

        :param starts: The nodes the piece can set off from
        :type starts: frozenset[NodeType]
        :param destinations: The nodes it can stop on
        :type destinations: frozenset[NodeType]
        :param costs: Lowest cost to reach each node
        :type costs: dict[NodeType, float]
        :param previous: The node before each one on its cheapest path
        :type previous: dict[NodeType, NodeType]
        """
        self.starts: frozenset[NodeType] = starts
        self.destinations: frozenset[NodeType] = destinations
        self._costs: dict[NodeType, float] = costs
        self._previous: dict[NodeType, NodeType] = previous

    def get_cost(self, destination: NodeType) -> float:
        """
        Get the cost of moving to a destination.

        :param destination: One of the destinations
        :type destination: NodeType
        :returns: The cost of the cheapest path
        :rtype: float
        :raises KeyError: If the piece cannot stop there
        """
        self._check_destination(destination)
        return self._costs[destination]

    def get_path(self, destination: NodeType) -> list[NodeType]:
        """
        Get the cheapest path to a destination.

        :param destination: One of the destinations
        :type destination: NodeType
        :returns: Each node along the way, from the first after the start to the
                  destination
        :rtype: list[NodeType]
        :raises KeyError: If the piece cannot stop there
        """
        self._check_destination(destination)
        path = []
        current = destination
        while current not in self.starts:
            path.append(current)
            current = self._previous[current]
        return path[::-1]

    def _check_destination(self, node: NodeType) -> None:
        """
        Check that a node is a destination.

        :param node: The node
        :type node: NodeType
        :raises KeyError: If it is not
        """
        if node not in self.destinations:
            raise KeyError(f"{node} is not a destination")


def find_reachable(starts: Collection[NodeType], allowance: float,
                   get_neighbors: Callable[[NodeType], Iterable[NodeType]],
                   get_entry_cost: Callable[[NodeType], float | None],
                   can_stop: Callable[[NodeType], bool],
                   must_stop: Callable[[NodeType], bool] | None = None,
                   start_cost: float = 0.0) -> Reachable[NodeType]:
    """
    Find every node that can be reached within a movement allowance.

    Each function is called at most once for each node within reach or next to
    it. On a grid, the number of nodes grows with the square of the allowance, so
    this is meant to run when a piece is selected, not every frame.

    Neighbors are best stored, as in BoardPlace.neighbors, because finding them
    again for every search takes longer than the rest of it.

    :param starts: The nodes to move from
    :type starts: Collection[NodeType]
    :param allowance: The highest total cost of a move
    :type allowance: float
    :param get_neighbors: Returns the nodes that a piece can go to next
    :type get_neighbors: Callable[[NodeType], Iterable[NodeType]]
    :param get_entry_cost: Returns the cost of moving onto a node from any
                           neighbor, or None if it cannot be entered
    :type get_entry_cost: Callable[[NodeType], float or None]
    :param can_stop: Returns whether a move can end on a node that can be entered
    :type can_stop: Callable[[NodeType], bool]
    :param must_stop: Returns whether entering a node ends the move. Defaults to
                      None, if there are no such nodes.
    :type must_stop: Callable[[NodeType], bool] or None
    :param start_cost: Cost of setting off, added to every move. Defaults to 0.
    :type start_cost: float
    :returns: The nodes that can be reached
    :rtype: Reachable[NodeType]
    :raises ValueError: If a cost is negative
    """
    if start_cost < 0.0:
        raise ValueError(f"Cost to set off is negative: {start_cost}")
    costs = {start: start_cost for start in starts}
    previous: dict[NodeType, NodeType] = {}
    entry_costs: dict[NodeType, float | None] = {}

    # Always continue from the cheapest node found so far. Nothing found later
    # can then be a cheaper way to it, so each node is finished once. The order
    # number breaks ties, because nodes themselves may not be comparable.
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

        for neighbor in get_neighbors(current):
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

    destinations = frozenset(node for node in costs if node not in starts and can_stop(node))
    return Reachable(frozenset(starts), destinations, costs, previous)
