"""
Currency display component for BeatClicker.

This module provides the CurrencyDisplay component which shows the
player's current note count and passive income in the top-left corner.

Classes:
- CurrencyDisplay: Shows note count and income per beat
"""

from typing import Tuple, Callable, Optional

import pygame

from beatclicker.ui.components import Component, COLOR_TEXT


# Subdued color for income display
COLOR_INCOME = (180, 180, 180)


class CurrencyDisplay(Component):
    """
    Display component showing the current note count and passive income.

    Renders "Notes: {count}" on the first line and "(+X/beat)" on the
    second line. Updates dynamically by calling the provided getter functions.

    :ivar get_notes: Function that returns the current note count
    :vartype get_notes: Callable[[], int]
    :ivar get_income: Function that returns passive income per beat
    :vartype get_income: Optional[Callable[[], int]]
    :ivar font: The PyGame font used for note count
    :vartype font: pygame.font.Font
    :ivar income_font: The PyGame font used for income display
    :vartype income_font: pygame.font.Font
    :ivar color: The text color as RGB tuple
    :vartype color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 get_notes: Callable[[], int],
                 get_income: Optional[Callable[[], int]] = None,
                 font_size: int = 28,
                 color: Tuple[int, int, int] = COLOR_TEXT) -> None:
        """
        Initialize the currency display.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the display
        :type position: Tuple[int, int]
        :param get_notes: Function that returns the current note count
        :type get_notes: Callable[[], int]
        :param get_income: Function that returns passive income per beat
        :type get_income: Optional[Callable[[], int]]
        :param font_size: The font size in points. Defaults to 28.
        :type font_size: int
        :param color: The text color. Defaults to off-white.
        :type color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.get_notes = get_notes
        self.get_income = get_income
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
        notes = self.get_notes()
        text = f"Notes: {notes}"
        text_surface = self.font.render(text, True, self.color)
        self.surface.blit(text_surface, self.position)

        # Draw income per beat below note count
        if self.get_income is not None:
            income = self.get_income()
            income_text = f"(+{income}/beat)"
            income_surface = self.income_font.render(income_text, True, COLOR_INCOME)
            income_y = self.position[1] + text_surface.get_height() + 2
            self.surface.blit(income_surface, (self.position[0], income_y))
