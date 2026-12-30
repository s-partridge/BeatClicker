"""
Images for things on the board, such as pieces.

Classes:
    Sprite: An image that can be drawn at any size, tinted and outlined
"""

from __future__ import annotations

from collections import OrderedDict
from functools import lru_cache
from typing import Sequence

import pygame

from beatclicker.engine.math.vec2 import Vec2

# Longest side of an image painted from a polygon, in pixels. Shrinking it
# smooths its edges, so it should be at least twice as large as it is ever drawn.
PAINTED_SIZE = 256

# Shortest side of the smallest copy of an original that is kept, in pixels
SMALLEST_LEVEL = 16

# How many finished images a sprite keeps. Zooming makes one for each size.
MAX_FINISHED_IMAGES = 64

# An outline goes around the pixels with more alpha than this, which are at least
# half opaque. Fainter ones, such as a glow, are left out of an outlined image.
OUTLINE_ALPHA_THRESHOLD = 127

WHITE = (255, 255, 255)


class Sprite:
    """
    An image that can be drawn at any size, tinted and outlined.

    Everything that looks alike should share one sprite, such as every ship of the
    same class. Finished images are kept, so each one is made only once, however
    many things use it. The least recently used are dropped.

    The original image is never changed. Tinting multiplies it by a color: white
    becomes the color, gray a darker shade of it, and black stays black. The
    outline follows the image's alpha, so it fits any image, and goes around the
    outside.

    Instance Variables
    ==================

    :ivar size: Width and height that the image covers, in local units
    :vartype size: Vec2
    :ivar center: Where the middle of the image is, in local space
    :vartype center: Vec2
    :ivar _levels: The original image, then copies that are each half as large as
                   the one before. Finished images are made from the smallest one
                   that is large enough, because shrinking a large image is slow.
                   Their colors are already multiplied by their alpha. Otherwise,
                   the colors of transparent pixels would show at the edges.
    :vartype _levels: list[pygame.Surface]
    :ivar _finished: Finished images by what was asked for, most recently used last
    :vartype _finished: OrderedDict[tuple, pygame.Surface]
    """

    def __init__(self, image: pygame.Surface, size: Vec2, center: Vec2 = Vec2()) -> None:
        """
        Initialize the sprite.

        :param image: The image, with the top facing up
        :type image: pygame.Surface
        :param size: Width and height that the image covers, in local units
        :type size: Vec2
        :param center: Where the middle of the image is, in local space. Defaults
                       to the origin.
        :type center: Vec2
        :raises ValueError: If the size is not positive
        """
        if size.x <= 0.0 or size.y <= 0.0:
            raise ValueError(f"A sprite's size must be positive, got {size}")
        self.size: Vec2 = size
        self.center: Vec2 = center
        original = pygame.Surface(image.get_size(), pygame.SRCALPHA, 32)
        original.blit(image, (0, 0))
        self._levels: list[pygame.Surface] = [original.premul_alpha()]
        while min(self._levels[-1].get_size()) >= 2 * SMALLEST_LEVEL:
            width, height = self._levels[-1].get_size()
            self._levels.append(
                pygame.transform.smoothscale(self._levels[-1], (width // 2, height // 2)))
        self._finished: OrderedDict[tuple, pygame.Surface] = OrderedDict()

    @classmethod
    def from_polygon(cls, points: Sequence[Vec2],
                     color: tuple[int, int, int] = WHITE) -> Sprite:
        """
        Create a sprite by painting a polygon.

        :param points: The polygon's corners, in local space
        :type points: Sequence[Vec2]
        :param color: Color to paint it. Defaults to white, which can be tinted
                      any color.
        :type color: tuple[int, int, int]
        :returns: The sprite, which covers the same area as the polygon
        :rtype: Sprite
        :raises ValueError: If there are fewer than three points, or they are all
                            in one horizontal or vertical line
        """
        if len(points) < 3:
            raise ValueError(f"A polygon needs at least 3 points, got {len(points)}")
        left, right = min(point.x for point in points), max(point.x for point in points)
        bottom, top = min(point.y for point in points), max(point.y for point in points)
        size = Vec2(right - left, top - bottom)
        if size.x <= 0.0 or size.y <= 0.0:
            raise ValueError("A polygon needs both a width and a height")

        scale = PAINTED_SIZE / max(size.x, size.y)
        width, height = max(1, round(size.x * scale)), max(1, round(size.y * scale))
        image = pygame.Surface((width, height), pygame.SRCALPHA, 32)
        # The last pixel in each direction is one less than the size
        pygame.draw.polygon(image, color, [
            ((point.x - left) / size.x * (width - 1), (top - point.y) / size.y * (height - 1))
            for point in points])
        return cls(image, size, Vec2((left + right) / 2.0, (bottom + top) / 2.0))

    def get_image(self, size: tuple[int, int], angle: int = 0,
                  color: tuple[int, int, int] = WHITE,
                  outline_color: tuple[int, int, int] | None = None,
                  outline_width: int = 1) -> pygame.Surface:
        """
        Get a finished image. It is shared, so it must not be changed.

        Its colors are already multiplied by its alpha, so it has to be drawn with
        pygame.BLEND_PREMULTIPLIED. It is larger than the size asked for if it is
        turned or outlined, but its middle is always the middle of the sprite.

        :param size: Width and height in pixels, before turning or outlining it
        :type size: tuple[int, int]
        :param angle: How far to turn it counterclockwise, in degrees. Defaults
                      to 0.
        :type angle: int
        :param color: Color to multiply it by. Defaults to white, which leaves it
                      as it is.
        :type color: tuple[int, int, int]
        :param outline_color: Outline color, or None for no outline. Defaults to
                              None.
        :type outline_color: tuple[int, int, int] or None
        :param outline_width: Width of the outline in pixels, whatever the size of
                              the image. Defaults to 1.
        :type outline_width: int
        :returns: The image
        :rtype: pygame.Surface
        """
        key = (size, angle, color, outline_color, outline_width)
        image = self._finished.get(key)
        if image is not None:
            self._finished.move_to_end(key)
            return image

        image = pygame.transform.smoothscale(self._find_level(size), size)
        if angle != 0:
            image = pygame.transform.rotozoom(image, angle, 1.0)
        if color != WHITE:
            image.fill(color, special_flags=pygame.BLEND_RGB_MULT)
        if outline_color is not None and outline_width > 0:
            image = _add_outline(image, outline_color, outline_width)
        self._finished[key] = image
        if len(self._finished) > MAX_FINISHED_IMAGES:
            self._finished.popitem(last=False)
        return image

    def _find_level(self, size: tuple[int, int]) -> pygame.Surface:
        """
        Find the smallest copy of the original that is large enough to shrink.

        :param size: Width and height to shrink it to, in pixels
        :type size: tuple[int, int]
        :returns: A copy at least twice as large each way, so that it stays sharp,
                  or the original if none is
        :rtype: pygame.Surface
        """
        for level in reversed(self._levels):
            width, height = level.get_size()
            if width >= 2 * size[0] and height >= 2 * size[1]:
                return level
        return self._levels[0]


def _add_outline(image: pygame.Surface, color: tuple[int, int, int],
                 width: int) -> pygame.Surface:
    """
    Make a copy of an image with an outline around it.

    :param image: The image, with its colors multiplied by its alpha
    :type image: pygame.Surface
    :param color: Outline color
    :type color: tuple[int, int, int]
    :param width: Width of the outline in pixels
    :type width: int
    :returns: The outlined image, which is larger by the width on every side
    :rtype: pygame.Surface
    """
    shape = pygame.mask.from_surface(image, OUTLINE_ALPHA_THRESHOLD)
    # Convolving stamps a disc on every pixel of the shape, which grows it evenly.
    # The result is larger by the disc's radius on every side.
    grown = shape.convolve(_get_disc(width))
    outlined = grown.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))
    # Faint pixels at the edges are outside the shape. They would discolor the
    # outline, and reach past it at the corners.
    trimmed = shape.to_surface(setsurface=image, unsetcolor=(0, 0, 0, 0))
    outlined.blit(trimmed, (width, width), special_flags=pygame.BLEND_PREMULTIPLIED)
    return outlined


@lru_cache(maxsize=None)
def _get_disc(radius: int) -> pygame.mask.Mask:
    """
    Get a filled disc.

    :param radius: Its radius in pixels, not counting the one in the middle
    :type radius: int
    :returns: The disc, which is shared, so it must not be changed
    :rtype: pygame.mask.Mask
    """
    side = 2 * radius + 1
    disc = pygame.mask.Mask((side, side))
    for x in range(side):
        for y in range(side):
            if (x - radius) ** 2 + (y - radius) ** 2 <= radius ** 2:
                disc.set_at((x, y))
    return disc
