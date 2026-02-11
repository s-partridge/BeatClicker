"""
Store panel component for BeatClicker.

This module provides the StorePanel component, a placeholder
right-side panel that will eventually contain purchasable upgrades.

Classes:
- StorePanel: Right-side store interface placeholder
"""

from typing import Tuple

import pygame

from beatclicker.ui.components import (
    Component, Panel, Label, COLOR_PANEL_BG, COLOR_TEXT, COLOR_ACCENT_SECONDARY
)


class StorePanel(Component):
    """
    Placeholder store panel on the right side of the screen.

    Displays a panel with a "Store" header. Will eventually contain
    instrument and upgrade buttons.

    :ivar width: The panel width in pixels
    :vartype width: int
    :ivar height: The panel height in pixels
    :vartype height: int
    :ivar panel: The background panel component
    :vartype panel: Panel
    :ivar header_label: The "Store" header label
    :vartype header_label: Label
    :ivar placeholder_label: The "(TBD)" placeholder text
    :vartype placeholder_label: Label
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int) -> None:
        """
        Initialize the store panel.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the panel
        :type position: Tuple[int, int]
        :param width: The panel width in pixels
        :type width: int
        :param height: The panel height in pixels
        :type height: int
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height

        # Create background panel
        self.panel = Panel(
            surface=surface,
            position=position,
            width=width,
            height=height,
            bg_color=COLOR_PANEL_BG,
            border_color=COLOR_ACCENT_SECONDARY,
            border_width=2
        )

        # Create header label
        header_x = position[0] + 20
        header_y = position[1] + 15
        self.header_label = Label(
            surface=surface,
            position=(header_x, header_y),
            text="Store",
            font_size=32,
            color=COLOR_TEXT
        )

        # Create placeholder label
        placeholder_x = position[0] + width // 2 - 30
        placeholder_y = position[1] + height // 2
        self.placeholder_label = Label(
            surface=surface,
            position=(placeholder_x, placeholder_y),
            text="(TBD)",
            font_size=24,
            color=(150, 150, 150)
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event. Store panel does not yet respond to events.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        pass

    def update(self, dt: int) -> None:
        """
        Update the store panel. Currently has no dynamic state.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        pass

    def draw(self) -> None:
        """
        Render the store panel to its surface.
        """
        self.panel.draw()
        self.header_label.draw()
        self.placeholder_label.draw()
