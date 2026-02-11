"""
Chain display component for BeatClicker.

This module provides the ChainDisplay component which shows the
player's current chain count and multiplier.

Classes:
- ChainDisplay: Shows chain count and multiplier
"""

from typing import Tuple, Callable

import pygame

from beatclicker.ui.components import Component, COLOR_TEXT, COLOR_ACCENT_PRIMARY


class ChainDisplay(Component):
    """
    Display component showing the current chain count and multiplier.

    Renders the chain count prominently with the multiplier below it.
    The display pulses or highlights when chain is active.

    :ivar get_chain: Function that returns the current chain count
    :vartype get_chain: Callable[[], int]
    :ivar get_multiplier: Function that returns the current multiplier
    :vartype get_multiplier: Callable[[], float]
    :ivar font_large: Font for the chain count
    :vartype font_large: pygame.font.Font
    :ivar font_small: Font for the multiplier
    :vartype font_small: pygame.font.Font
    :ivar color: The text color
    :vartype color: Tuple[int, int, int]
    :ivar accent_color: Color for active chain highlight
    :vartype accent_color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 get_chain: Callable[[], int],
                 get_multiplier: Callable[[], float],
                 color: Tuple[int, int, int] = COLOR_TEXT,
                 accent_color: Tuple[int, int, int] = COLOR_ACCENT_PRIMARY) -> None:
        """
        Initialize the chain display.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the display (centered)
        :type position: Tuple[int, int]
        :param get_chain: Function that returns the current chain count
        :type get_chain: Callable[[], int]
        :param get_multiplier: Function that returns the current multiplier
        :type get_multiplier: Callable[[], float]
        :param color: The text color. Defaults to off-white.
        :type color: Tuple[int, int, int]
        :param accent_color: Color when chain is active. Defaults to primary accent.
        :type accent_color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.get_chain = get_chain
        self.get_multiplier = get_multiplier
        self.font_large = pygame.font.Font(None, 48)
        self.font_small = pygame.font.Font(None, 24)
        self.color = color
        self.accent_color = accent_color

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event. Chain display does not respond to events.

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
        Render the chain display to its surface.
        """
        chain = self.get_chain()
        multiplier = self.get_multiplier()

        # Choose color based on chain status
        if chain > 0:
            current_color = self.accent_color
        else:
            current_color = self.color

        # Draw chain count
        chain_text = f"Chain: {chain}"
        chain_surface = self.font_large.render(chain_text, True, current_color)
        chain_rect = chain_surface.get_rect(center=self.position)
        self.surface.blit(chain_surface, chain_rect)

        # Draw multiplier below chain count
        if chain > 0:
            mult_text = f"x{multiplier:.1f}"
            mult_surface = self.font_small.render(mult_text, True, current_color)
            mult_pos = (self.position[0], self.position[1] + 30)
            mult_rect = mult_surface.get_rect(center=mult_pos)
            self.surface.blit(mult_surface, mult_rect)
