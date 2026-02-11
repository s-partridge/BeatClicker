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

    The chain builds with PERFECT and GOOD clicks, breaks on EARLY clicks
    or when a beat completes without a successful click (unless grace
    counter permits).

    :ivar chain: Current chain count (consecutive successful clicks)
    :vartype chain: int
    :ivar grace_max: Maximum missed beats before chain breaks
    :vartype grace_max: int
    :ivar grace_remaining: Remaining grace allowance
    :vartype grace_remaining: int
    :ivar had_successful_click: Whether current beat had a successful click
    :vartype had_successful_click: bool
    :ivar multiplier_increment: Bonus multiplier per chain level
    :vartype multiplier_increment: float
    :ivar multiplier_max: Maximum total multiplier from chain
    :vartype multiplier_max: float
    """

    def __init__(self,
                 multiplier_increment: float = CHAIN_MULTIPLIER_INCREMENT,
                 multiplier_max: float = CHAIN_MULTIPLIER_MAX,
                 grace_max: int = 0) -> None:
        """
        Initialize the chain tracker.

        :param multiplier_increment: Multiplier bonus per chain. Defaults to 0.1.
        :type multiplier_increment: float
        :param multiplier_max: Maximum chain multiplier. Defaults to 2.0.
        :type multiplier_max: float
        :param grace_max: Missed beats allowed before chain breaks. Defaults to 0.
        :type grace_max: int
        """
        self.chain = 0
        self.multiplier_increment = multiplier_increment
        self.multiplier_max = multiplier_max
        self.grace_max = grace_max
        self.grace_remaining = grace_max
        self.had_successful_click = False

    def on_click_result(self, result: ClickResult) -> None:
        """
        Update chain state based on a click result.

        PERFECT and GOOD clicks build the chain and restore grace.
        EARLY clicks break the chain immediately (no grace).
        LATE and BLOCKED clicks have no effect.

        :param result: The click timing result
        :type result: ClickResult
        """
        if result == ClickResult.PERFECT or result == ClickResult.GOOD:
            self.chain += 1
            self.had_successful_click = True
            self.grace_remaining = self.grace_max
        elif result == ClickResult.EARLY:
            self.chain = 0
            self.grace_remaining = self.grace_max
        # LATE and BLOCKED do not affect chain

    def on_beat_complete(self) -> None:
        """
        Handle beat completion.

        If no successful click occurred this beat, consume grace or
        break the chain. Reset the successful click flag for the next beat.
        """
        if not self.had_successful_click:
            if self.chain > 0:
                if self.grace_remaining > 0:
                    self.grace_remaining -= 1
                else:
                    self.chain = 0

        # Reset for next beat
        self.had_successful_click = False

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

    def get_grace_remaining(self) -> int:
        """
        Return remaining grace allowance.

        :returns: Number of missed beats still allowed
        :rtype: int
        """
        return self.grace_remaining

    def set_grace_max(self, grace_max: int) -> None:
        """
        Set the maximum grace allowance.

        :param grace_max: New maximum missed beats allowed
        :type grace_max: int
        """
        self.grace_max = grace_max
        # Don't reduce current grace below new max
        if self.grace_remaining > grace_max:
            self.grace_remaining = grace_max

    def reset(self) -> None:
        """
        Reset the chain and grace to initial state.
        """
        self.chain = 0
        self.grace_remaining = self.grace_max
        self.had_successful_click = False
