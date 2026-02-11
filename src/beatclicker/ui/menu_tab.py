"""
Menu tab component for BeatClicker.

This module provides the MenuTab component, a placeholder
hamburger menu button in the top-right corner.

Classes:
- MenuTab: Top-right menu button placeholder
"""

from typing import Tuple

import pygame

from beatclicker.ui.components import (
    Component, COLOR_ACCENT_SECONDARY, COLOR_TEXT
)


class MenuTab(Component):
    """
    Placeholder menu button in the top-right corner.

    Displays a hamburger icon (three horizontal lines) that will
    eventually open a settings menu.

    :ivar width: The button width in pixels
    :vartype width: int
    :ivar height: The button height in pixels
    :vartype height: int
    :ivar bg_color: The button background color
    :vartype bg_color: Tuple[int, int, int]
    :ivar icon_color: The hamburger icon color
    :vartype icon_color: Tuple[int, int, int]
    :ivar hover: Whether the mouse is hovering over the button
    :vartype hover: bool
    :ivar rect: The button rectangle for hit detection
    :vartype rect: pygame.Rect
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int = 40, height: int = 40,
                 bg_color: Tuple[int, int, int] = COLOR_ACCENT_SECONDARY,
                 icon_color: Tuple[int, int, int] = COLOR_TEXT) -> None:
        """
        Initialize the menu tab.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the button
        :type position: Tuple[int, int]
        :param width: The button width in pixels. Defaults to 40.
        :type width: int
        :param height: The button height in pixels. Defaults to 40.
        :type height: int
        :param bg_color: The background color.
        :type bg_color: Tuple[int, int, int]
        :param icon_color: The icon color.
        :type icon_color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height
        self.bg_color = bg_color
        self.icon_color = icon_color
        self.hover = False
        self.rect = pygame.Rect(position[0], position[1], width, height)

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event, detecting hover state.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and self.rect.collidepoint(event.pos):
                # TODO: Open menu when implemented
                pass

    def update(self, dt: int) -> None:
        """
        Update the menu tab. Currently has no dynamic state.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        pass

    def draw(self) -> None:
        """
        Render the menu tab to its surface.
        """
        # Draw background with hover effect
        color = self.bg_color
        if self.hover:
            color = tuple(min(c + 20, 255) for c in self.bg_color)

        pygame.draw.rect(self.surface, color, self.rect)

        # Draw hamburger icon (three horizontal lines)
        x, y = self.position
        line_width = 20
        line_height = 3
        line_spacing = 6
        start_x = x + (self.width - line_width) // 2
        start_y = y + (self.height - (3 * line_height + 2 * line_spacing)) // 2

        for i in range(3):
            line_y = start_y + i * (line_height + line_spacing)
            line_rect = pygame.Rect(start_x, line_y, line_width, line_height)
            pygame.draw.rect(self.surface, self.icon_color, line_rect)
