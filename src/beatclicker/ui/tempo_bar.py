"""
Tempo bar component for BeatClicker.

This module provides the TempoBar component which displays an
animated bar showing beat progress with timing windows.

Classes:
- TempoBar: Animated horizontal tempo progress bar
"""

from typing import Tuple, Callable

import pygame

from beatclicker.ui.components import (
    Component, COLOR_ACCENT_PRIMARY, COLOR_ACCENT_SECONDARY, COLOR_TEXT
)


# Colors for timing zones
COLOR_PERFECT_ZONE = (255, 215, 0)  # Gold for perfect
COLOR_GOOD_ZONE = (100, 180, 100)   # Green for good


class TempoBar(Component):
    """
    Animated horizontal bar showing beat progress and timing windows.

    Displays a track with a marker that sweeps left to right. The timing
    windows (early/good, perfect, late/good) are shown as colored zones.
    The beat "lands" at the center (phase 0.5).

    :ivar width: The bar width in pixels
    :vartype width: int
    :ivar height: The bar height in pixels
    :vartype height: int
    :ivar get_beat_phase: Function returning current beat phase (0.0 to 1.0)
    :vartype get_beat_phase: Callable[[], float]
    :ivar get_window_phases: Function returning (early_phase, late_phase)
    :vartype get_window_phases: Callable[[], Tuple[float, float]]
    :ivar get_perfect_half_width_phase: Function returning perfect zone half-width as phase
    :vartype get_perfect_half_width_phase: Callable[[], float]
    :ivar track_color: The track background color
    :vartype track_color: Tuple[int, int, int]
    :ivar marker_color: The marker color
    :vartype marker_color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int,
                 get_beat_phase: Callable[[], float],
                 get_window_phases: Callable[[], Tuple[float, float]],
                 get_perfect_half_width_phase: Callable[[], float],
                 track_color: Tuple[int, int, int] = COLOR_ACCENT_SECONDARY,
                 marker_color: Tuple[int, int, int] = COLOR_ACCENT_PRIMARY
                 ) -> None:
        """
        Initialize the tempo bar.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the bar
        :type position: Tuple[int, int]
        :param width: The bar width in pixels
        :type width: int
        :param height: The bar height in pixels
        :type height: int
        :param get_beat_phase: Function returning beat phase (0.0 to 1.0)
        :type get_beat_phase: Callable[[], float]
        :param get_window_phases: Function returning window bounds as phases
        :type get_window_phases: Callable[[], Tuple[float, float]]
        :param get_perfect_half_width_phase: Function returning perfect zone half-width
        :type get_perfect_half_width_phase: Callable[[], float]
        :param track_color: The track background color.
        :type track_color: Tuple[int, int, int]
        :param marker_color: The marker color.
        :type marker_color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height
        self.get_beat_phase = get_beat_phase
        self.get_window_phases = get_window_phases
        self.get_perfect_half_width_phase = get_perfect_half_width_phase
        self.track_color = track_color
        self.marker_color = marker_color

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event. Tempo bar does not respond to events.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        pass

    def update(self, dt: int) -> None:
        """
        Update the tempo bar. Timing is managed externally by BeatTracker.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        pass

    def draw(self) -> None:
        """
        Render the tempo bar to its surface.
        """
        x, y = self.position
        beat_progress = self.get_beat_phase()
        window_start, window_end = self.get_window_phases()
        perfect_half = self.get_perfect_half_width_phase()

        # Draw track background
        track_rect = pygame.Rect(x, y, self.width, self.height)
        pygame.draw.rect(self.surface, self.track_color, track_rect)

        # Calculate zone positions
        center_phase = 0.5
        perfect_start = center_phase - perfect_half
        perfect_end = center_phase + perfect_half

        # Draw good zones (early and late)
        self._draw_zone(x, y, window_start, perfect_start, COLOR_GOOD_ZONE, 60)
        self._draw_zone(x, y, perfect_end, window_end, COLOR_GOOD_ZONE, 60)

        # Draw perfect zone
        self._draw_zone(x, y, perfect_start, perfect_end, COLOR_PERFECT_ZONE, 100)

        # Draw center line (beat target)
        center_x = x + int(center_phase * self.width)
        pygame.draw.line(
            self.surface, COLOR_TEXT,
            (center_x, y - 4), (center_x, y + self.height + 4), 2
        )

        # Draw marker
        marker_width = 8
        marker_x = x + int(beat_progress * (self.width - marker_width))
        marker_rect = pygame.Rect(marker_x, y - 2, marker_width, self.height + 4)
        pygame.draw.rect(self.surface, self.marker_color, marker_rect)

        # Draw track border
        pygame.draw.rect(self.surface, self.marker_color, track_rect, 2)

    def _draw_zone(self, bar_x: int, bar_y: int,
                   start_phase: float, end_phase: float,
                   color: Tuple[int, int, int], alpha: int) -> None:
        """
        Draw a semi-transparent timing zone.

        :param bar_x: Bar x position
        :type bar_x: int
        :param bar_y: Bar y position
        :type bar_y: int
        :param start_phase: Zone start as phase (0.0-1.0)
        :type start_phase: float
        :param end_phase: Zone end as phase (0.0-1.0)
        :type end_phase: float
        :param color: Zone color RGB
        :type color: Tuple[int, int, int]
        :param alpha: Transparency (0-255)
        :type alpha: int
        """
        # Clamp phases to valid range
        start_phase = max(0.0, min(1.0, start_phase))
        end_phase = max(0.0, min(1.0, end_phase))

        if end_phase <= start_phase:
            return

        zone_x = bar_x + int(start_phase * self.width)
        zone_width = int((end_phase - start_phase) * self.width)

        if zone_width <= 0:
            return

        zone_surface = pygame.Surface((zone_width, self.height), pygame.SRCALPHA)
        zone_surface.fill((*color, alpha))
        self.surface.blit(zone_surface, (zone_x, bar_y))
