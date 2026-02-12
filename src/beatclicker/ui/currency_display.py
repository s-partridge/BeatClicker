"""
Currency display component for BeatClicker.

This module provides the CurrencyDisplay component which shows the
player's current note count and passive income in the top-left corner.

Classes:
- CurrencyDisplay: Shows note count and income per beat
"""

from typing import Dict, Tuple

import pygame

from beatclicker.core.instrument import Instrument
from beatclicker.core.player_state import PlayerState
from beatclicker.ui.components import Component, COLOR_TEXT


# Subdued color for income display
COLOR_INCOME = (180, 180, 180)


class CurrencyDisplay(Component):
    """
    Display component showing the current note count and passive income.

    Renders "Notes: {count}" on the first line and "(+X/beat)" on the
    second line. Reads directly from player state.

    :ivar player_state: Player state containing currency and inventory
    :vartype player_state: PlayerState
    :ivar catalog: Dictionary of instrument definitions for income calculation
    :vartype catalog: Dict[str, Instrument]
    :ivar font: The PyGame font used for note count
    :vartype font: pygame.font.Font
    :ivar income_font: The PyGame font used for income display
    :vartype income_font: pygame.font.Font
    :ivar color: The text color as RGB tuple
    :vartype color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 player_state: PlayerState,
                 catalog: Dict[str, Instrument],
                 font_size: int = 28,
                 color: Tuple[int, int, int] = COLOR_TEXT) -> None:
        """
        Initialize the currency display.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the display
        :type position: Tuple[int, int]
        :param player_state: Player state for currency and inventory
        :type player_state: PlayerState
        :param catalog: Instrument catalog for income calculation
        :type catalog: Dict[str, Instrument]
        :param font_size: The font size in points. Defaults to 28.
        :type font_size: int
        :param color: The text color. Defaults to off-white.
        :type color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.player_state = player_state
        self.catalog = catalog
        self.font = pygame.font.Font(None, font_size)
        self.income_font = pygame.font.Font(None, font_size - 6)
        self.color = color

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event. Currency display does not respond to events.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        pass

    def update(self, dt: int) -> None:
        """
        Update the display. The display reads values dynamically when drawn.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        pass

    def draw(self) -> None:
        """
        Render the currency display to its surface.
        """
        text = f"Notes: {self.player_state.notes}"
        text_surface = self.font.render(text, True, self.color)
        self.surface.blit(text_surface, self.position)

        # Draw income per beat below note count
        income = self.player_state.get_idle_income(self.catalog)
        income_text = f"(+{income}/beat)"
        income_surface = self.income_font.render(income_text, True, COLOR_INCOME)
        income_y = self.position[1] + text_surface.get_height() + 2
        self.surface.blit(income_surface, (self.position[0], income_y))
