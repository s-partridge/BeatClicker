"""
Calibration panel component for BeatClicker.

This module provides a debug/testing panel with controls for
tempo, timing offset, and scroll speed adjustment.

Classes:
- CalibrationPanel: Panel with tempo, offset, and scroll speed controls
"""

from typing import Tuple, Callable

import pygame

from beatclicker.ui.components import (
    Component, Panel, Button, Label,
    COLOR_PANEL_BG, COLOR_TEXT, COLOR_ACCENT_SECONDARY
)


# Adjustment increments
BPM_INCREMENT = 10.0
OFFSET_INCREMENT = 10.0
SCROLL_INCREMENT = 0.5

# BPM limits
BPM_MIN = 60.0
BPM_MAX = 240.0

# Offset limits (milliseconds)
OFFSET_MIN = -200.0
OFFSET_MAX = 200.0

# Scroll speed limits (beats visible)
SCROLL_MIN = 1.0
SCROLL_MAX = 5.0


class CalibrationPanel(Component):
    """
    Debug panel with tempo, offset, and scroll speed controls.

    Provides +/- buttons for adjusting BPM, calibration offset,
    and scroll speed, with labels showing current values.

    :ivar width: The panel width in pixels
    :vartype width: int
    :ivar height: The panel height in pixels
    :vartype height: int
    :ivar get_bpm: Function returning current BPM
    :vartype get_bpm: Callable[[], float]
    :ivar set_bpm: Function to set BPM
    :vartype set_bpm: Callable[[float], None]
    :ivar get_offset: Function returning current offset in ms
    :vartype get_offset: Callable[[], float]
    :ivar set_offset: Function to set offset in ms
    :vartype set_offset: Callable[[float], None]
    :ivar get_scroll: Function returning current scroll speed
    :vartype get_scroll: Callable[[], float]
    :ivar set_scroll: Function to set scroll speed
    :vartype set_scroll: Callable[[float], None]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int,
                 get_bpm: Callable[[], float],
                 set_bpm: Callable[[float], None],
                 get_offset: Callable[[], float],
                 set_offset: Callable[[float], None],
                 get_scroll: Callable[[], float],
                 set_scroll: Callable[[float], None]) -> None:
        """
        Initialize the calibration panel.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the panel
        :type position: Tuple[int, int]
        :param width: The panel width in pixels
        :type width: int
        :param height: The panel height in pixels
        :type height: int
        :param get_bpm: Function returning current BPM
        :type get_bpm: Callable[[], float]
        :param set_bpm: Function to set BPM
        :type set_bpm: Callable[[float], None]
        :param get_offset: Function returning current offset in ms
        :type get_offset: Callable[[], float]
        :param set_offset: Function to set offset in ms
        :type set_offset: Callable[[float], None]
        :param get_scroll: Function returning scroll speed (beats visible)
        :type get_scroll: Callable[[], float]
        :param set_scroll: Function to set scroll speed
        :type set_scroll: Callable[[float], None]
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height
        self.get_bpm = get_bpm
        self.set_bpm = set_bpm
        self.get_offset = get_offset
        self.set_offset = set_offset
        self.get_scroll = get_scroll
        self.set_scroll = set_scroll

        self._set_up_components()

    def _set_up_components(self) -> None:
        """
        Create the panel's internal components.
        """
        x, y = self.position
        button_width = 30
        button_height = 25

        # Background panel
        self.panel = Panel(
            surface=self.surface,
            position=self.position,
            width=self.width,
            height=self.height,
            bg_color=COLOR_PANEL_BG,
            border_color=COLOR_ACCENT_SECONDARY,
            border_width=1
        )

        # Header
        self.header_label = Label(
            surface=self.surface,
            position=(x + 10, y + 8),
            text="Settings",
            font_size=20,
            color=COLOR_TEXT
        )

        # BPM controls
        bpm_row_y = y + 35
        self.bpm_label = Label(
            surface=self.surface,
            position=(x + 10, bpm_row_y + 3),
            text="BPM:",
            font_size=18,
            color=COLOR_TEXT
        )

        self.bpm_minus_button = Button(
            surface=self.surface,
            position=(x + 55, bpm_row_y),
            width=button_width,
            height=button_height,
            text="-",
            on_click=self._decrease_bpm,
            font_size=18
        )

        self.bpm_plus_button = Button(
            surface=self.surface,
            position=(x + 130, bpm_row_y),
            width=button_width,
            height=button_height,
            text="+",
            on_click=self._increase_bpm,
            font_size=18
        )

        # Offset controls
        offset_row_y = y + 65
        self.offset_label = Label(
            surface=self.surface,
            position=(x + 10, offset_row_y + 3),
            text="Offset:",
            font_size=18,
            color=COLOR_TEXT
        )

        self.offset_minus_button = Button(
            surface=self.surface,
            position=(x + 55, offset_row_y),
            width=button_width,
            height=button_height,
            text="-",
            on_click=self._decrease_offset,
            font_size=18
        )

        self.offset_plus_button = Button(
            surface=self.surface,
            position=(x + 130, offset_row_y),
            width=button_width,
            height=button_height,
            text="+",
            on_click=self._increase_offset,
            font_size=18
        )

        # Scroll speed controls
        scroll_row_y = y + 95
        self.scroll_label = Label(
            surface=self.surface,
            position=(x + 10, scroll_row_y + 3),
            text="Speed:",
            font_size=18,
            color=COLOR_TEXT
        )

        self.scroll_minus_button = Button(
            surface=self.surface,
            position=(x + 55, scroll_row_y),
            width=button_width,
            height=button_height,
            text="-",
            on_click=self._decrease_scroll,
            font_size=18
        )

        self.scroll_plus_button = Button(
            surface=self.surface,
            position=(x + 130, scroll_row_y),
            width=button_width,
            height=button_height,
            text="+",
            on_click=self._increase_scroll,
            font_size=18
        )

        # Collect interactive components for event routing
        self.buttons = [
            self.bpm_minus_button,
            self.bpm_plus_button,
            self.offset_minus_button,
            self.offset_plus_button,
            self.scroll_minus_button,
            self.scroll_plus_button
        ]

    def _increase_bpm(self) -> None:
        """
        Increase BPM by the increment amount.
        """
        new_bpm = min(self.get_bpm() + BPM_INCREMENT, BPM_MAX)
        self.set_bpm(new_bpm)

    def _decrease_bpm(self) -> None:
        """
        Decrease BPM by the increment amount.
        """
        new_bpm = max(self.get_bpm() - BPM_INCREMENT, BPM_MIN)
        self.set_bpm(new_bpm)

    def _increase_offset(self) -> None:
        """
        Increase offset by the increment amount.
        """
        new_offset = min(self.get_offset() + OFFSET_INCREMENT, OFFSET_MAX)
        self.set_offset(new_offset)

    def _decrease_offset(self) -> None:
        """
        Decrease offset by the increment amount.
        """
        new_offset = max(self.get_offset() - OFFSET_INCREMENT, OFFSET_MIN)
        self.set_offset(new_offset)

    def _increase_scroll(self) -> None:
        """
        Increase scroll speed (more beats visible, slower movement).
        """
        new_scroll = min(self.get_scroll() + SCROLL_INCREMENT, SCROLL_MAX)
        self.set_scroll(new_scroll)

    def _decrease_scroll(self) -> None:
        """
        Decrease scroll speed (fewer beats visible, faster movement).
        """
        new_scroll = max(self.get_scroll() - SCROLL_INCREMENT, SCROLL_MIN)
        self.set_scroll(new_scroll)

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event, routing to buttons.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        for button in self.buttons:
            button.handle_event(event)

    def update(self, dt: int) -> None:
        """
        Update the panel. Currently has no dynamic state.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        pass

    def draw(self) -> None:
        """
        Render the calibration panel to its surface.
        """
        # Draw background
        self.panel.draw()

        # Draw header
        self.header_label.draw()

        font = pygame.font.Font(None, 18)

        # Draw BPM row
        self.bpm_label.draw()
        self.bpm_minus_button.draw()
        self.bpm_plus_button.draw()
        bpm_value = f"{int(self.get_bpm())}"
        value_surface = font.render(bpm_value, True, COLOR_TEXT)
        self.surface.blit(value_surface, (self.position[0] + 93, self.position[1] + 38))

        # Draw offset row
        self.offset_label.draw()
        self.offset_minus_button.draw()
        self.offset_plus_button.draw()
        offset_value = f"{int(self.get_offset())}ms"
        value_surface = font.render(offset_value, True, COLOR_TEXT)
        self.surface.blit(value_surface, (self.position[0] + 88, self.position[1] + 68))

        # Draw scroll speed row
        self.scroll_label.draw()
        self.scroll_minus_button.draw()
        self.scroll_plus_button.draw()
        scroll_value = f"{self.get_scroll():.1f}"
        value_surface = font.render(scroll_value, True, COLOR_TEXT)
        self.surface.blit(value_surface, (self.position[0] + 93, self.position[1] + 98))
