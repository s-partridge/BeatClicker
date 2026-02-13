"""
File I/O system for save/load management.

This system handles serialization and deserialization of player state
to JSON format for persistent saves.

Classes:
    FileSystem: System for handling save/load operations
"""

import json
import os
from typing import Any

from beatclicker.engine.system import System
from beatclicker.core.player_state import PlayerState


# Current save format version
SAVE_VERSION = 2


class FileSystem(System):
    """
    System for handling save/load operations.

    Serializes PlayerState to JSON and restores it on load. Handles
    version checking for format migrations.

    Instance Variables
    ==================

    :ivar player_state: Reference to the player state
    :vartype player_state: PlayerState or None
    """

    def __init__(
        self,
        player_state: PlayerState | None = None,
        name: str | None = None
    ) -> None:
        """
        Initialize the file system.

        :param player_state: The player state to save/restore. Can also be
            set later via set_player_state().
        :type player_state: PlayerState or None
        :param name: Human-readable name. Defaults to "FileSystem".
        :type name: str or None
        """
        super().__init__(name)
        self.player_state: PlayerState | None = player_state

    def set_player_state(self, player_state: PlayerState) -> None:
        """
        Set the player state reference for save/load operations.

        :param player_state: The player state to save/restore
        :type player_state: PlayerState
        """
        self.player_state = player_state

    def save(self, file_path: str) -> bool:
        """
        Save current player state to a file.

        :param file_path: Path to the save file
        :type file_path: str
        :returns: True if save succeeded, False otherwise
        :rtype: bool
        """
        if self.player_state is None:
            return False

        save_data = self._build_save_data()

        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(save_data, f, indent=2)
            return True
        except (IOError, OSError):
            return False

    def load(self, file_path: str) -> bool:
        """
        Load player state from a file.

        :param file_path: Path to the save file
        :type file_path: str
        :returns: True if load succeeded, False if file not found or invalid
        :rtype: bool
        """
        if self.player_state is None:
            return False

        if not os.path.exists(file_path):
            return False

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                save_data = json.load(f)
        except (IOError, OSError, json.JSONDecodeError):
            return False

        return self._apply_save_data(save_data)

    def save_json(self, file_path: str, data: Any) -> bool:
        """
        Save arbitrary data to a JSON file.

        Generic JSON save function for reusable file I/O.

        :param file_path: Path to the file
        :type file_path: str
        :param data: Data to serialize (must be JSON-serializable)
        :type data: Any
        :returns: True if save succeeded
        :rtype: bool
        """
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            return True
        except (IOError, OSError, TypeError):
            return False

    def load_json(self, file_path: str) -> Any | None:
        """
        Load data from a JSON file.

        Generic JSON load function for reusable file I/O.

        :param file_path: Path to the file
        :type file_path: str
        :returns: Loaded data, or None if load failed
        :rtype: Any or None
        """
        if not os.path.exists(file_path):
            return None

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (IOError, OSError, json.JSONDecodeError):
            return None

    def _build_save_data(self) -> dict:
        """
        Build the save data dictionary from current player state.

        :returns: Save data dictionary
        :rtype: dict
        """
        if self.player_state is None:
            return {}

        return {
            "version": SAVE_VERSION,
            "player": self.player_state.to_dict()
        }

    def _apply_save_data(self, save_data: dict) -> bool:
        """
        Apply loaded save data to the player state.

        :param save_data: The loaded save data dictionary
        :type save_data: dict
        :returns: True if data was applied successfully
        :rtype: bool
        """
        if self.player_state is None:
            return False

        version = save_data.get("version")
        if version is None:
            return False

        # Handle version migrations
        if version > SAVE_VERSION:
            # Save is from a newer version - can't load
            return False

        if version == 1:
            # Migrate from v1 format (CurrencyManager/InstrumentManager)
            return self._migrate_v1(save_data)

        # Version 2: new PlayerState format
        player_data = save_data.get("player", {})
        new_state = PlayerState.from_dict(player_data)

        # Apply to existing player state
        self.player_state.notes = new_state.notes
        self.player_state.inventory = new_state.inventory
        self.player_state.calibration_offset = new_state.calibration_offset

        return True

    def _migrate_v1(self, save_data: dict) -> bool:
        """
        Migrate from v1 save format to current format.

        V1 format:
        {
            "version": 1,
            "currency": {"notes": int},
            "purchases": {"instruments": {"drum": int, "trumpet": int, "violin": int}}
        }

        :param save_data: The v1 save data
        :type save_data: dict
        :returns: True if migration succeeded
        :rtype: bool
        """
        if self.player_state is None:
            return False

        # Extract currency
        currency = save_data.get("currency", {})
        notes = currency.get("notes", 0)

        # Extract and convert instruments
        # V1 used lowercase names, v2 uses IDs
        purchases = save_data.get("purchases", {})
        old_instruments = purchases.get("instruments", {})

        # V1 keys map directly to v2 instrument IDs
        inventory = {}
        for key, count in old_instruments.items():
            if isinstance(count, int) and count > 0:
                inventory[key] = count

        # Apply migrated data
        self.player_state.notes = notes
        self.player_state.inventory = inventory
        self.player_state.calibration_offset = 0.0  # Not in v1

        return True
