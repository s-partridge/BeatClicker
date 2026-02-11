"""
Currency management for BeatClicker.

This module manages the player's note currency, handling earnings
and expenditures.

Classes:
- CurrencyManager: Manages note currency
"""


class CurrencyManager:
    """
    Manage the player's note currency.

    Tracks the current note count and provides functions for adding
    notes (with optional multiplier) and spending notes.

    :ivar notes: Current note count
    :vartype notes: int
    """

    def __init__(self, initial_notes: int = 0) -> None:
        """
        Initialize the currency manager.

        :param initial_notes: Starting note count. Defaults to 0.
        :type initial_notes: int
        """
        self.notes = initial_notes

    def get_notes(self) -> int:
        """
        Return the current note count.

        :returns: Current notes
        :rtype: int
        """
        return self.notes

    def add_notes(self, amount: int, multiplier: float = 1.0) -> int:
        """
        Add notes to the player's total.

        The amount is multiplied by the given multiplier before adding.

        :param amount: Base amount of notes to add
        :type amount: int
        :param multiplier: Multiplier to apply. Defaults to 1.0.
        :type multiplier: float
        :returns: The actual amount added (after multiplier)
        :rtype: int
        """
        earned = int(amount * multiplier)
        self.notes += earned
        return earned

    def spend_notes(self, amount: int) -> bool:
        """
        Attempt to spend notes.

        :param amount: Amount of notes to spend
        :type amount: int
        :returns: True if successful, False if insufficient notes
        :rtype: bool
        """
        if amount > self.notes:
            return False
        self.notes -= amount
        return True

    def can_afford(self, amount: int) -> bool:
        """
        Check if the player can afford a given amount.

        :param amount: Amount to check
        :type amount: int
        :returns: True if notes >= amount
        :rtype: bool
        """
        return self.notes >= amount
