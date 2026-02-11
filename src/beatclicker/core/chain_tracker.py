"""
Chain tracking for BeatClicker.

This module tracks consecutive successful clicks and calculates
the resulting multiplier bonus.

Classes:
- ChainTracker: Tracks click chains and calculates multipliers
"""

from beatclicker.core.beat_tracker import ClickResult


# Chain multiplier increment per successful click
CHAIN_MULTIPLIER_INCREMENT = 0.1

# Maximum chain multiplier bonus
CHAIN_MULTIPLIER_MAX = 2.0


class ChainTracker:
    """
    Track consecutive successful clicks and calculate multiplier bonus.

    The chain builds with PERFECT and GOOD clicks, breaks on EARLY clicks,
    and is unaffected by LATE or BLOCKED clicks.

    :ivar chain: Current chain count (consecutive successful clicks)
    :vartype chain: int
    :ivar multiplier_increment: Bonus multiplier per chain level
    :vartype multiplier_increment: float
    :ivar multiplier_max: Maximum total multiplier from chain
    :vartype multiplier_max: float
    """

    def __init__(self,
                 multiplier_increment: float = CHAIN_MULTIPLIER_INCREMENT,
                 multiplier_max: float = CHAIN_MULTIPLIER_MAX) -> None:
        """
        Initialize the chain tracker.

        :param multiplier_increment: Multiplier bonus per chain. Defaults to 0.1.
        :type multiplier_increment: float
        :param multiplier_max: Maximum chain multiplier. Defaults to 2.0.
        :type multiplier_max: float
        """
        self.chain = 0
        self.multiplier_increment = multiplier_increment
        self.multiplier_max = multiplier_max

    def on_click_result(self, result: ClickResult) -> None:
        """
        Update chain state based on a click result.

        PERFECT and GOOD clicks build the chain. EARLY clicks break it.
        LATE and BLOCKED clicks have no effect.

        :param result: The click timing result
        :type result: ClickResult
        """
        if result == ClickResult.PERFECT or result == ClickResult.GOOD:
            self.chain += 1
        elif result == ClickResult.EARLY:
            self.chain = 0
        # LATE and BLOCKED do not affect chain

    def get_chain(self) -> int:
        """
        Return the current chain count.

        :returns: Number of consecutive successful clicks
        :rtype: int
        """
        return self.chain

    def get_multiplier(self) -> float:
        """
        Calculate the current chain multiplier.

        The multiplier starts at 1.0 and increases by the increment
        for each chain level, up to the maximum.

        :returns: Current chain multiplier (1.0 to multiplier_max)
        :rtype: float
        """
        bonus = self.chain * self.multiplier_increment
        return min(1.0 + bonus, self.multiplier_max)

    def reset(self) -> None:
        """
        Reset the chain to zero.
        """
        self.chain = 0
