"""
Instrument type definitions for BeatClicker.

This module provides the InstrumentType enum used by the pattern manager
for instrument identification in musical pattern generation.

Note: This module is deprecated. InstrumentType exists only for backward
compatibility with PatternManager. New code should use instrument IDs
from the catalog instead.

Classes:
- InstrumentType: Enum of available instrument types
"""

from enum import Enum, auto


class InstrumentType(Enum):
    """
    Enumeration of available instrument types.

    Used by PatternManager to identify instruments for pattern generation.
    This enum is deprecated; new code should use string instrument IDs.
    """

    DRUM = auto()
    TRUMPET = auto()
    VIOLIN = auto()
