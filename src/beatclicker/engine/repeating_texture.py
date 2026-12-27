"""
Image that repeats across an area.

Classes:
    RepeatingTexture: Image drawn as an endless grid of copies
"""

from __future__ import annotations

import math

import pygame

from beatclicker.engine.math.affine2d import Affine2D

# Largest width and height of one scaled block, in pixels
MAX_BLOCK_SIZE = 128

# Smaller copies of the image are made down to about this size, in pixels
MIN_LEVEL_SIZE = 32


class RepeatingTexture:
    """
    Image drawn as an endless grid of copies.

    The size of one copy is in local units, so the texture scales with the
    view. One copy's top left corner is at the local origin.

    TODO: Copies are always drawn upright. In a rotated view, the texture moves
    and scales with its owner but does not turn with it.

    Performance
    ===========

    Scaling the image is the main cost, and is needed only when the scale
    changes. Each copy is divided into blocks that are scaled when first
    needed, so a view that shows part of a copy scales only that part.

    Images are scaled from the smallest of several half-size copies that is
    still large enough. This is faster than scaling down from the full image,
    and keeps fine detail from flickering as the scale changes.

    A copy only a few pixels across is slow to draw, since it takes many of
    them to cover an area.

    Instance Variables
    ==================

    :ivar width: Width of one copy, in local units
    :vartype width: float
    :ivar height: Height of one copy, in local units
    :vartype height: float
    :ivar _image: The original image
    :vartype _image: pygame.Surface
    :ivar _levels: The image, then copies each half the size of the last, in
                   the pixel format of the surface being drawn onto
    :vartype _levels: list[pygame.Surface]
    :ivar _pixel_format: Pixel format of the levels
    :vartype _pixel_format: tuple or None
    :ivar _copy_size: Exact size of a copy in pixels that the blocks were
                      scaled for
    :vartype _copy_size: tuple[float, float] or None
    :ivar _blocks: Scaled blocks, by column and row within a copy, and by size
    :vartype _blocks: dict[tuple[int, int, tuple[int, int]], pygame.Surface]
    :ivar _used_surfaces: The surfaces that the blocks are part of
    :vartype _used_surfaces: list[pygame.Surface]
    :ivar _spare_surfaces: Surfaces left over from discarded blocks
    :vartype _spare_surfaces: list[pygame.Surface]
    """

    def __init__(self, image: pygame.Surface, width: float) -> None:
        """
        Initialize the texture.

        :param image: The image. Must be 24 or 32 bits per pixel.
        :type image: pygame.Surface
        :param width: Width of one copy, in local units. The height follows
                      from the image's proportions.
        :type width: float
        :raises ValueError: If width is not positive
        """
        if width <= 0.0:
            raise ValueError(f"Texture width must be positive, got {width}")
        self.width: float = width
        self.height: float = width * image.get_height() / image.get_width()
        self._image: pygame.Surface = image
        self._levels: list[pygame.Surface] = []
        self._pixel_format: tuple | None = None
        self._copy_size: tuple[float, float] | None = None
        self._blocks: dict[tuple[int, int, tuple[int, int]], pygame.Surface] = {}
        self._used_surfaces: list[pygame.Surface] = []
        self._spare_surfaces: list[pygame.Surface] = []

    def cover(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Cover a surface's clip area with the texture.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        self._match_format(surface)

        # The exact size, which is usually not a whole number of pixels.
        # Rounding it would move each copy further out of place than the last.
        scale_x = math.hypot(local_to_screen.a, local_to_screen.c)
        scale_y = math.hypot(local_to_screen.b, local_to_screen.d)
        copy_size = (max(1.0, self.width * scale_x), max(1.0, self.height * scale_y))
        if copy_size != self._copy_size:
            self._clear_blocks()
            self._copy_size = copy_size

        clip = surface.get_clip()
        columns = _get_visible_blocks(copy_size[0], local_to_screen.tx, clip.left, clip.right)
        rows = _get_visible_blocks(copy_size[1], local_to_screen.ty, clip.top, clip.bottom)
        surface.blits([(self._get_block(column, row, (width, height)), (x, y))
                       for row, y, height in rows for column, x, width in columns], False)

    def _match_format(self, surface: pygame.Surface) -> None:
        """
        Prepare the levels in a surface's pixel format, which makes drawing
        onto it fast. Does nothing if they already match.

        :param surface: The surface that will be drawn onto
        :type surface: pygame.Surface
        """
        pixel_format = (surface.get_bitsize(), surface.get_masks())
        if pixel_format == self._pixel_format:
            return
        self._pixel_format = pixel_format
        self._clear_blocks()
        self._spare_surfaces.clear()

        level = pygame.Surface(self._image.get_size(), 0, surface)
        level.blit(self._image, (0, 0))
        self._levels = [level]
        while min(level.get_size()) >= 2 * MIN_LEVEL_SIZE:
            level = pygame.transform.smoothscale(
                level, (level.get_width() // 2, level.get_height() // 2))
            self._levels.append(level)

    def _get_block(self, column: int, row: int, size: tuple[int, int]) -> pygame.Surface:
        """
        Get one scaled block of a copy, scaling it if it is new.

        :param column: The block's column within the copy
        :type column: int
        :param row: The block's row within the copy
        :type row: int
        :param size: The block's width and height in pixels
        :type size: tuple[int, int]
        :returns: The block
        :rtype: pygame.Surface
        """
        key = (column, row, size)
        block = self._blocks.get(key)
        if block is None:
            width, height = self._copy_size
            level = self._levels[0]
            for smaller in self._levels[1:]:
                if smaller.get_width() < width or smaller.get_height() < height:
                    break
                level = smaller

            left, right = _divide(level.get_width(), _count_blocks(width), column)
            top, bottom = _divide(level.get_height(), _count_blocks(height), row)
            source = level.subsurface((left, top, max(1, right - left), max(1, bottom - top)))

            # Blocks are replaced whenever the scale changes, so their surfaces
            # are reused. One is large enough for a block of any size.
            if self._spare_surfaces:
                block_surface = self._spare_surfaces.pop()
            else:
                block_surface = pygame.Surface((MAX_BLOCK_SIZE + 1, MAX_BLOCK_SIZE + 1), 0, level)
            self._used_surfaces.append(block_surface)
            block = block_surface.subsurface((0, 0, *size))
            pygame.transform.smoothscale(source, size, block)
            self._blocks[key] = block
        return block

    def _clear_blocks(self) -> None:
        """
        Discard every scaled block, keeping their surfaces for new ones.
        """
        self._blocks.clear()
        self._spare_surfaces += self._used_surfaces
        self._used_surfaces.clear()


def _count_blocks(copy_length: float) -> int:
    """
    Get the number of blocks a copy is divided into along one axis.

    :param copy_length: Length of a copy along the axis, in pixels
    :type copy_length: float
    :returns: The number of blocks
    :rtype: int
    """
    return math.ceil(copy_length / MAX_BLOCK_SIZE)


def _divide(length: int, count: int, index: int) -> tuple[int, int]:
    """
    Get one part of a length that is divided as evenly as whole pixels allow.

    :param length: The length to divide, in pixels
    :type length: int
    :param count: Number of parts
    :type count: int
    :param index: The part's index
    :type index: int
    :returns: The part's first pixel, and the pixel after its last
    :rtype: tuple[int, int]
    """
    return length * index // count, length * (index + 1) // count


def _get_visible_blocks(copy_length: float, origin: float, start: int,
                        end: int) -> list[tuple[int, int, int]]:
    """
    Find the blocks that reach a range of pixels along one axis.

    Each block starts at its exact position, rounded down, and ends where the
    next one starts. Blocks therefore fit together without gaps, are never more
    than a pixel out of place, and vary in length by a pixel.

    :param copy_length: Exact length of a copy along the axis, in pixels
    :type copy_length: float
    :param origin: Exact position where one of the copies starts
    :type origin: float
    :param start: The first pixel of the range
    :type start: int
    :param end: The pixel after the last of the range
    :type end: int
    :returns: Each block's index within its copy, the pixel it starts at, and
              its length in pixels
    :rtype: list[tuple[int, int, int]]
    """
    block_count = _count_blocks(copy_length)
    block_length = copy_length / block_count

    # Number the blocks of every copy in one sequence, from the origin
    number = math.floor((start - origin) / block_length)
    blocks = []
    block_start = math.floor(origin + number * block_length)
    while block_start < end:
        block_end = math.floor(origin + (number + 1) * block_length)
        if block_end > block_start:
            blocks.append((number % block_count, block_start, block_end - block_start))
        block_start = block_end
        number += 1
    return blocks
