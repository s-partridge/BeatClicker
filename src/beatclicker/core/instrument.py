"""
Instrument definition for BeatClicker.

This module defines the Instrument class, which consolidates all properties
of a purchasable instrument: identity, economy stats, and MIDI configuration.

Classes:
- Instrument: Complete instrument definition with economy and audio properties
"""

from typing import Any, Dict


# Default cost scaling: cost doubles every 3 purchases
DEFAULT_COST_SCALE = 2 ** (1 / 3)


class Instrument:
    """
    Complete definition of a purchasable instrument.

    Consolidates identity, economy configuration, and MIDI audio settings
    into a single class.

    Identity
    ========

    :ivar id: Unique identifier used for saves and lookups
    :vartype id: str
    :ivar name: Display name shown in the UI
    :vartype name: str

    Economy
    =======

    :ivar base_cost: Starting purchase price in notes
    :vartype base_cost: int
    :ivar cost_scale: Multiplier applied per purchase for cost scaling
    :vartype cost_scale: float
    :ivar income_per_beat: Notes earned per beat when owned
    :vartype income_per_beat: int

    MIDI Configuration
    ==================

    :ivar midi_program: General MIDI program number (0-127)
    :vartype midi_program: int
    :ivar midi_channel: MIDI channel (0-15, channel 9 reserved for percussion)
    :vartype midi_channel: int
    :ivar is_percussion: Whether this instrument uses drum channel semantics
    :vartype is_percussion: bool
    :ivar default_note: Default MIDI note number (60 = middle C)
    :vartype default_note: int

    MIDI Modulation
    ---------------

    :ivar velocity: Default note velocity (0-127)
    :vartype velocity: int
    :ivar attack: Attack time in milliseconds
    :vartype attack: int
    :ivar release: Release time in milliseconds
    :vartype release: int
    :ivar cutoff: Filter cutoff frequency (0-127, where 127 is fully open)
    :vartype cutoff: int
    """

    def __init__(
        self,
        id: str,
        name: str,
        base_cost: int,
        income_per_beat: int,
        midi_program: int,
        midi_channel: int,
        default_note: int,
        is_percussion: bool = False,
        cost_scale: float = DEFAULT_COST_SCALE,
        velocity: int = 100,
        attack: int = 10,
        release: int = 100,
        cutoff: int = 127
    ) -> None:
        """
        Initialize an instrument with all configuration properties.

        :param id: Unique identifier used for saves and lookups
        :type id: str
        :param name: Display name shown in the UI
        :type name: str
        :param base_cost: Starting purchase price in notes
        :type base_cost: int
        :param income_per_beat: Notes earned per beat when owned
        :type income_per_beat: int
        :param midi_program: General MIDI program number (0-127)
        :type midi_program: int
        :param midi_channel: MIDI channel (0-15, channel 9 for percussion)
        :type midi_channel: int
        :param default_note: Default MIDI note number (60 = middle C)
        :type default_note: int
        :param is_percussion: Whether this uses drum channel semantics. Defaults to False.
        :type is_percussion: bool
        :param cost_scale: Multiplier applied per purchase. Defaults to DEFAULT_COST_SCALE.
        :type cost_scale: float
        :param velocity: Default note velocity (0-127). Defaults to 100.
        :type velocity: int
        :param attack: Attack time in milliseconds. Defaults to 10.
        :type attack: int
        :param release: Release time in milliseconds. Defaults to 100.
        :type release: int
        :param cutoff: Filter cutoff frequency (0-127). Defaults to 127 (fully open).
        :type cutoff: int
        """
        # Identity
        self.id = id
        self.name = name

        # Economy
        self.base_cost = base_cost
        self.cost_scale = cost_scale
        self.income_per_beat = income_per_beat

        # MIDI configuration
        self.midi_program = midi_program
        self.midi_channel = midi_channel
        self.is_percussion = is_percussion
        self.default_note = default_note

        # MIDI modulation
        self.velocity = velocity
        self.attack = attack
        self.release = release
        self.cutoff = cutoff

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Instrument":
        """
        Construct an Instrument from a dictionary.

        Creates an Instrument instance from a dictionary, typically loaded
        from JSON configuration. Required keys: id, name, base_cost,
        income_per_beat, midi_program, midi_channel, default_note.
        Optional keys use class defaults if not present.

        :param data: Dictionary containing instrument properties
        :type data: Dict[str, Any]
        :returns: New Instrument instance
        :rtype: Instrument
        :raises KeyError: If a required key is missing
        """
        return cls(
            id=data["id"],
            name=data["name"],
            base_cost=data["base_cost"],
            income_per_beat=data["income_per_beat"],
            midi_program=data["midi_program"],
            midi_channel=data["midi_channel"],
            default_note=data["default_note"],
            is_percussion=data.get("is_percussion", False),
            cost_scale=data.get("cost_scale", DEFAULT_COST_SCALE),
            velocity=data.get("velocity", 100),
            attack=data.get("attack", 10),
            release=data.get("release", 100),
            cutoff=data.get("cutoff", 127)
        )

    def get_cost(self, owned_count: int) -> int:
        """
        Calculate the purchase cost based on how many are already owned.

        :param owned_count: Number of this instrument currently owned
        :type owned_count: int
        :returns: Cost in notes for the next purchase
        :rtype: int
        """
        return round(self.base_cost * (self.cost_scale ** owned_count))
