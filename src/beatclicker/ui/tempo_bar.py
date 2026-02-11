"""
Tempo bar component for BeatClicker.

This module provides the TempoBar component which displays an
animated bar showing beat progress with a traveling marker.

Classes:
- TempoBar: Animated horizontal tempo progress bar
"""

from typing import Tuple

import pygame

from beatclicker.ui.components import (
    Component, COLOR_ACCENT_PRIMARY, COLOR_ACCENT_SECONDARY
)


# Default tempo: 120 BPM = 500ms per beat
DEFAULT_BEAT_DURATION_MS = 500

# Hit zone as fraction of bar width (centered)
HIT_ZONE_WIDTH_FRACTION = 0.15


class TempoBar(Component):
    """
    Animated horizontal bar showing beat progress.

    Displays a track with a marker that sweeps left to right
    in time with the beat. Includes a hit zone indicator in
    the center where players should click.

    :ivar width: The bar width in pixels
    :vartype width: int
    :ivar height: The bar height in pixels
    :vartype height: int
    :ivar beat_duration_ms: Duration of one beat in milliseconds
    :vartype beat_duration_ms: int
    :ivar beat_progress: Current progress through the beat (0.0 to 1.0)
    :vartype beat_progress: float
    :ivar track_color: The track background color
    :vartype track_color: Tuple[int, int, int]
    :ivar marker_color: The marker color
    :vartype marker_color: Tuple[int, int, int]
    :ivar hit_zone_color: The hit zone indicator color
    :vartype hit_zone_color: Tuple[int, int, int]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int,
                 beat_duration_ms: int = DEFAULT_BEAT_DURATION_MS,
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
        :param beat_duration_ms: Duration of one beat in ms. Defaults to 500.
        :type beat_duration_ms: int
        :param track_color: The track background color.
        :type track_color: Tuple[int, int, int]
        :param marker_color: The marker color.
        :type marker_color: Tuple[int, int, int]
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height
        self.beat_duration_ms = beat_duration_ms
        self.beat_progress = 0.0
        self.track_color = track_color
        self.marker_color = marker_color
        # Hit zone is a semi-transparent version of marker color
        self.hit_zone_color = (
            marker_color[0], marker_color[1], marker_color[2]
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event. Tempo bar does not respond to events.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        pass

    def update(self, dt: int) -> None:
        """
        Update the beat progress based on elapsed time.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        # Advance progress
        self.beat_progress += dt / self.beat_duration_ms

        # Wrap around when beat completes
        if self.beat_progress >= 1.0:
            self.beat_progress -= 1.0

    def draw(self) -> None:
        """
        Render the tempo bar to its surface.
        """
        x, y = self.position

        # Draw track background
        track_rect = pygame.Rect(x, y, self.width, self.height)
        pygame.draw.rect(self.surface, self.track_color, track_rect)

        # Draw hit zone (centered region)
        hit_zone_width = int(self.width * HIT_ZONE_WIDTH_FRACTION)
        hit_zone_x = x + (self.width - hit_zone_width) // 2
        hit_zone_rect = pygame.Rect(hit_zone_x, y, hit_zone_width, self.height)

        # Create a semi-transparent surface for hit zone
        hit_zone_surface = pygame.Surface(
            (hit_zone_width, self.height), pygame.SRCALPHA
        )
        hit_zone_surface.fill((*self.hit_zone_color, 80))
        self.surface.blit(hit_zone_surface, (hit_zone_x, y))

        # Draw marker
        marker_width = 8
        marker_x = x + int(self.beat_progress * (self.width - marker_width))
        marker_rect = pygame.Rect(marker_x, y - 2, marker_width, self.height + 4)
        pygame.draw.rect(self.surface, self.marker_color, marker_rect)

        # Draw track border
        pygame.draw.rect(
            self.surface, self.marker_color, track_rect, 2
        )
