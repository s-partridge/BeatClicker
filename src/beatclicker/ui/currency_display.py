"""
Currency display component for BeatClicker.

This module provides the CurrencyDisplay component which shows the
player's current note count in the top-left corner.

Classes:
- CurrencyDisplay: Shows "Notes: {count}" text
"""

from typing import Tuple, Callable

import pygame

from beatclicker.ui.components import Component, COLOR_TEXT


class CurrencyDisplay(Component):
    """
    Display component showing the current note (currency) count.

    Renders "Notes: {count}" text and updates dynamically by
    calling the provided getter function.

    :ivar get_notes: Function that returns the current note count
    :vartype get_notes: Callable[[], int]
    :ivar font: The PyGame font used for rendering
    :vartype font: pygame.font.Font
    :ivar color: The text color as RGB tuple
    :vartype color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 get_notes: Callable[[], int],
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
        :param font_size: The font size in points. Defaults to 28.
        :type font_size: int
        :param color: The text color. Defaults to off-white.
        :type color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.get_notes = get_notes
        self.font = pygame.font.Font(None, font_size)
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
        Update the display. The display reads notes dynamically when drawn.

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
