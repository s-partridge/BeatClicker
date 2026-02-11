"""
Instrument management for BeatClicker.

This module manages purchasable instruments that contribute to idle
income generation. Each instrument has a base cost and provides
a certain amount of income per beat. Cost scales exponentially
with the number owned.

Classes:
- InstrumentType: Enum of available instrument types
- InstrumentManager: Tracks owned instruments and calculates income
"""

from enum import Enum, auto
from typing import Dict, List, NamedTuple


# Cost scaling: cost = base_cost * 2^(owned / COST_DOUBLING_INTERVAL)
# With interval=3, cost doubles every 3 purchases (~10x per 10 purchases)
COST_DOUBLING_INTERVAL = 3


class InstrumentType(Enum):
    """
    Enumeration of available instrument types.

    Each instrument type has associated configuration data
    accessible through INSTRUMENT_CONFIG.
    """

    DRUM = auto()
    TRUMPET = auto()
    VIOLIN = auto()


class InstrumentConfig(NamedTuple):
    """
    Configuration data for an instrument type.

    :ivar name: Display name of the instrument
    :vartype name: str
    :ivar base_cost: Base purchase cost in notes
    :vartype base_cost: int
    :ivar income_per_beat: Notes generated per beat when owned
    :vartype income_per_beat: int
    """

    name: str
    base_cost: int
    income_per_beat: int


# Configuration for each instrument type
INSTRUMENT_CONFIG: Dict[InstrumentType, InstrumentConfig] = {
    InstrumentType.DRUM: InstrumentConfig(
        name="Drum",
        base_cost=20,
        income_per_beat=1
    ),
    InstrumentType.TRUMPET: InstrumentConfig(
        name="Trumpet",
        base_cost=200,
        income_per_beat=3
    ),
    InstrumentType.VIOLIN: InstrumentConfig(
        name="Violin",
        base_cost=2000,
        income_per_beat=10
    ),
}


class InstrumentManager:
    """
    Manage owned instruments and calculate idle income.

    Tracks the quantity of each instrument type owned by the player
    and provides functions to calculate total idle income and
    purchase costs.

    :ivar owned: Count of each instrument type owned
    :vartype owned: Dict[InstrumentType, int]
    """

    def __init__(self) -> None:
        """
        Initialize the instrument manager with no owned instruments.
        """
        self.owned: Dict[InstrumentType, int] = {
            instrument_type: 0 for instrument_type in InstrumentType
        }

    def get_idle_income(self) -> int:
        """
        Calculate total idle income from all owned instruments.

        :returns: Total notes generated per beat
        :rtype: int
        """
        total = 0
        for instrument_type, count in self.owned.items():
            config = INSTRUMENT_CONFIG[instrument_type]
            total += config.income_per_beat * count
        return total

    def get_instrument_cost(self, instrument_type: InstrumentType) -> int:
        """
        Return the current cost to purchase an instrument.

        Cost scales exponentially: base_cost * 2^(owned / COST_DOUBLING_INTERVAL).
        This results in cost doubling every 3 purchases, or roughly 10x per
        10 purchases.

        :param instrument_type: The type of instrument
        :type instrument_type: InstrumentType
        :returns: Cost in notes
        :rtype: int
        """
        config = INSTRUMENT_CONFIG[instrument_type]
        owned = self.owned[instrument_type]
        cost = config.base_cost * (2 ** (owned / COST_DOUBLING_INTERVAL))
        return round(cost)

    def get_instrument_name(self, instrument_type: InstrumentType) -> str:
        """
        Return the display name of an instrument.

        :param instrument_type: The type of instrument
        :type instrument_type: InstrumentType
        :returns: Display name
        :rtype: str
        """
        return INSTRUMENT_CONFIG[instrument_type].name

    def get_instrument_income(self, instrument_type: InstrumentType) -> int:
        """
        Return the income per beat for an instrument type.

        :param instrument_type: The type of instrument
        :type instrument_type: InstrumentType
        :returns: Notes per beat
        :rtype: int
        """
        return INSTRUMENT_CONFIG[instrument_type].income_per_beat

    def get_owned_count(self, instrument_type: InstrumentType) -> int:
        """
        Return the count of owned instruments of a given type.

        :param instrument_type: The type of instrument
        :type instrument_type: InstrumentType
        :returns: Number owned
        :rtype: int
        """
        return self.owned[instrument_type]

    def purchase_instrument(self, instrument_type: InstrumentType) -> None:
        """
        Add one instrument of the given type to owned count.

        This function does not handle currency deduction; the caller
        is responsible for spending notes via CurrencyManager.

        :param instrument_type: The type of instrument to purchase
        :type instrument_type: InstrumentType
        """
        self.owned[instrument_type] += 1

    def get_all_instrument_types(self) -> List[InstrumentType]:
        """
        Return a list of all available instrument types.

        :returns: List of instrument types
        :rtype: List[InstrumentType]
        """
        return list(InstrumentType)
