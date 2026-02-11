"""
Save/load management for BeatClicker.

This module handles serialization and deserialization of game state
to JSON format for persistent saves.

Classes:
- SaveManager: Handles saving and loading game state
"""

import json
import os
from typing import Optional

from beatclicker.core.currency_manager import CurrencyManager
from beatclicker.core.instrument_manager import InstrumentManager, InstrumentType


# Current save format version
SAVE_VERSION = 1

# Map instrument type enum to save key strings
INSTRUMENT_SAVE_KEYS = {
    InstrumentType.DRUM: "drum",
    InstrumentType.TRUMPET: "trumpet",
    InstrumentType.VIOLIN: "violin",
}

# Reverse mapping for loading
INSTRUMENT_LOAD_KEYS = {v: k for k, v in INSTRUMENT_SAVE_KEYS.items()}


class SaveManager:
    """
    Handle saving and loading game state.

    Serializes game state to JSON and restores it on load. Handles
    version checking for future format migrations.

    :ivar currency_manager: Reference to the currency manager
    :vartype currency_manager: CurrencyManager
    :ivar instrument_manager: Reference to the instrument manager
    :vartype instrument_manager: InstrumentManager
    """

    def __init__(self, currency_manager: CurrencyManager,
                 instrument_manager: InstrumentManager) -> None:
        """
        Initialize the save manager with references to game managers.

        :param currency_manager: The currency manager to save/restore
        :type currency_manager: CurrencyManager
        :param instrument_manager: The instrument manager to save/restore
        :type instrument_manager: InstrumentManager
        """
        self.currency_manager = currency_manager
        self.instrument_manager = instrument_manager

    def save(self, file_path: str) -> bool:
        """
        Save current game state to a file.

        :param file_path: Path to the save file
        :type file_path: str
        :returns: True if save succeeded, False otherwise
        :rtype: bool
        """
        save_data = self._build_save_data()

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(save_data, f, indent=2)
            return True
        except (IOError, OSError):
            return False

    def load(self, file_path: str) -> bool:
        """
        Load game state from a file.

        :param file_path: Path to the save file
        :type file_path: str
        :returns: True if load succeeded, False if file not found or invalid
        :rtype: bool
        """
        if not os.path.exists(file_path):
            return False

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                save_data = json.load(f)
        except (IOError, OSError, json.JSONDecodeError):
            return False

        return self._apply_save_data(save_data)

    def _build_save_data(self) -> dict:
        """
        Build the save data dictionary from current game state.

        :returns: Save data dictionary
        :rtype: dict
        """
        # Build instruments dict
        instruments = {}
        for instrument_type in InstrumentType:
            key = INSTRUMENT_SAVE_KEYS.get(instrument_type)
            if key:
                instruments[key] = self.instrument_manager.get_owned_count(instrument_type)

        return {
            "version": SAVE_VERSION,
            "currency": {
                "notes": self.currency_manager.get_notes()
            },
            "purchases": {
                "instruments": instruments
            }
        }

    def _apply_save_data(self, save_data: dict) -> bool:
        """
        Apply loaded save data to the game managers.

        :param save_data: The loaded save data dictionary
        :type save_data: dict
        :returns: True if data was applied successfully
        :rtype: bool
        """
        # Check version
        version = save_data.get("version")
        if version is None:
            return False

        # Handle version migrations here if needed in the future
        if version > SAVE_VERSION:
            # Save is from a newer version - can't load
            return False

        # Restore currency
        currency = save_data.get("currency", {})
        notes = currency.get("notes", 0)
        self.currency_manager.notes = notes

        # Restore instruments
        purchases = save_data.get("purchases", {})
        instruments = purchases.get("instruments", {})

        for key, count in instruments.items():
            instrument_type = INSTRUMENT_LOAD_KEYS.get(key)
            if instrument_type and isinstance(count, int):
                self.instrument_manager.owned[instrument_type] = count

        return True
