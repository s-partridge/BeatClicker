"""
Main game class and loop for BeatClicker.

This module contains the Game class which manages the PyGame window,
event handling, and rendering of all UI components.

Classes:
- Game: Main game controller and loop manager
"""

from typing import List, Any

import pygame

from beatclicker.ui.components import Component
from beatclicker.ui.currency_display import CurrencyDisplay
from beatclicker.ui.beat_icon import BeatIcon
from beatclicker.ui.tempo_bar import TempoBar
from beatclicker.ui.store_panel import StorePanel
from beatclicker.ui.menu_tab import MenuTab


# Window dimensions
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE = "BeatClicker"

# Frame rate
TARGET_FPS = 60

# Color palette
COLOR_BACKGROUND = (26, 26, 46)  # #1a1a2e - dark navy


class Game:
    """
    Main game controller managing the window, event loop, and UI components.

    The Game class owns the PyGame display surface and clock, manages all
    UI components, and runs the main game loop following the standard pattern:
    handle events, update state, render, tick.

    :ivar screen: The main PyGame display surface
    :vartype screen: pygame.Surface
    :ivar clock: PyGame clock for frame rate control
    :vartype clock: pygame.Clock
    :ivar running: Whether the game loop should continue
    :vartype running: bool
    :ivar notes: Current currency count
    :vartype notes: int
    :ivar components: List of all UI components
    :vartype components: List[Component]
    """

    def __init__(self) -> None:
        """
        Initialize the game window and all UI components.
        """
        self.screen: pygame.Surface = pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT)
        )
        pygame.display.set_caption(WINDOW_TITLE)

        self.clock: pygame.time.Clock = pygame.time.Clock()
        self.running: bool = True
        self.notes: int = 0

        self.components: List[Component] = []
        self._set_up_components()

    def _set_up_components(self) -> None:
        """
        Create and position all UI components.
        """
        # Currency display in top-left
        self.currency_display = CurrencyDisplay(
            surface=self.screen,
            position=(20, 20),
            get_notes=self._get_notes
        )
        self.components.append(self.currency_display)

        # Beat icon in center
        center_x = WINDOW_WIDTH // 2
        center_y = WINDOW_HEIGHT // 2 - 40
        self.beat_icon = BeatIcon(
            surface=self.screen,
            position=(center_x, center_y),
            on_click=self._on_beat_click
        )
        self.components.append(self.beat_icon)

        # Tempo bar below beat icon
        tempo_bar_width = 400
        tempo_bar_x = center_x - tempo_bar_width // 2
        tempo_bar_y = center_y + 120
        self.tempo_bar = TempoBar(
            surface=self.screen,
            position=(tempo_bar_x, tempo_bar_y),
            width=tempo_bar_width,
            height=20
        )
        self.components.append(self.tempo_bar)

        # Store panel on right side
        store_width = 250
        store_height = 400
        store_x = WINDOW_WIDTH - store_width - 20
        store_y = (WINDOW_HEIGHT - store_height) // 2
        self.store_panel = StorePanel(
            surface=self.screen,
            position=(store_x, store_y),
            width=store_width,
            height=store_height
        )
        self.components.append(self.store_panel)

        # Menu tab in top-right
        self.menu_tab = MenuTab(
            surface=self.screen,
            position=(WINDOW_WIDTH - 60, 20)
        )
        self.components.append(self.menu_tab)

    def _get_notes(self) -> int:
        """
        Return the current note count.

        :returns: Current currency count
        :rtype: int
        """
        return self.notes

    def _on_beat_click(self) -> None:
        """
        Handle a successful beat click by incrementing notes.
        """
        self.notes += 1

    def run(self) -> None:
        """
        Run the main game loop.

        Process events, update components, render the frame, and control
        frame rate until the user exits.
        """
        while self.running:
            dt = self.clock.tick(TARGET_FPS)
            self._handle_events()
            self._update(dt)
            self._render()

    def _handle_events(self) -> None:
        """
        Process all pending PyGame events.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False

            # Pass events to all components
            for component in self.components:
                component.handle_event(event)

    def _update(self, dt: int) -> None:
        """
        Update all component states.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        for component in self.components:
            component.update(dt)

    def _render(self) -> None:
        """
        Render all components to the screen.
        """
        self.screen.fill(COLOR_BACKGROUND)

        for component in self.components:
            component.draw()

        pygame.display.flip()
