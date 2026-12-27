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
    :ivar _copy_size: Size in pixels the blocks were scaled for
    :vartype _copy_size: tuple[int, int] or None
    :ivar _blocks: Scaled blocks, by (column, row) within a copy
    :vartype _blocks: dict[tuple[int, int], pygame.Surface]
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
        self._copy_size: tuple[int, int] | None = None
        self._blocks: dict[tuple[int, int], pygame.Surface] = {}

    def cover(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Cover a surface's clip area with the texture.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        self._match_format(surface)

        # Whole-pixel copies fit together exactly, and keep the same shape when
        # the view moves by whole pixels
        scale_x = math.hypot(local_to_screen.a, local_to_screen.c)
        scale_y = math.hypot(local_to_screen.b, local_to_screen.d)
        copy_size = (max(1, round(self.width * scale_x)), max(1, round(self.height * scale_y)))
        if copy_size != self._copy_size:
            self._blocks.clear()
            self._copy_size = copy_size

        clip = surface.get_clip()
        [(origin_x, origin_y)] = local_to_screen.transform_points_to_pixels([(0.0, 0.0)])
        columns = _get_visible_blocks(copy_size[0], int(origin_x), clip.left, clip.right)
        rows = _get_visible_blocks(copy_size[1], int(origin_y), clip.top, clip.bottom)
        surface.blits([(self._get_block(column, row), (x, y))
                       for row, y in rows for column, x in columns], False)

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
        self._blocks.clear()

        level = pygame.Surface(self._image.get_size(), 0, surface)
        level.blit(self._image, (0, 0))
        self._levels = [level]
        while min(level.get_size()) >= 2 * MIN_LEVEL_SIZE:
            level = pygame.transform.smoothscale(
                level, (level.get_width() // 2, level.get_height() // 2))
            self._levels.append(level)

    def _get_block(self, column: int, row: int) -> pygame.Surface:
        """
        Get one scaled block of a copy, scaling it if it is new.

        :param column: The block's column within the copy
        :type column: int
        :param row: The block's row within the copy
        :type row: int
        :returns: The block
        :rtype: pygame.Surface
        """
        block = self._blocks.get((column, row))
        if block is None:
            width, height = self._copy_size
            level = self._levels[0]
            for smaller in self._levels[1:]:
                if smaller.get_width() < width or smaller.get_height() < height:
                    break
                level = smaller

            left, right = _get_block_edges(level.get_width(), _count_blocks(width), column)
            top, bottom = _get_block_edges(level.get_height(), _count_blocks(height), row)
            source = level.subsurface((left, top, max(1, right - left), max(1, bottom - top)))

            left, right = _get_block_edges(width, _count_blocks(width), column)
            top, bottom = _get_block_edges(height, _count_blocks(height), row)
            block = pygame.transform.smoothscale(source, (right - left, bottom - top))
            self._blocks[(column, row)] = block
        return block


def _count_blocks(copy_length: int) -> int:
    """
    Get the number of blocks a copy is divided into along one axis.

    :param copy_length: Length of a copy along the axis, in pixels
    :type copy_length: int
    :returns: The number of blocks
    :rtype: int
    """
    return math.ceil(copy_length / MAX_BLOCK_SIZE)


def _get_block_edges(length: int, block_count: int, index: int) -> tuple[int, int]:
    """
    Get where a block starts and ends when a length is divided evenly.

    :param length: The length to divide, in pixels
    :type length: int
    :param block_count: Number of blocks
    :type block_count: int
    :param index: The block's index
    :type index: int
    :returns: The block's first pixel, and the pixel after its last
    :rtype: tuple[int, int]
    """
    return length * index // block_count, length * (index + 1) // block_count


def _get_visible_blocks(copy_length: int, origin: int, start: int,
                        end: int) -> list[tuple[int, int]]:
    """
    Find the blocks that reach a range of pixels along one axis.

    :param copy_length: Length of a copy along the axis, in pixels
    :type copy_length: int
    :param origin: Where one of the copies starts
    :type origin: int
    :param start: The first pixel of the range
    :type start: int
    :param end: The pixel after the last of the range
    :type end: int
    :returns: Each block's index within its copy, and the pixel it starts at
    :rtype: list[tuple[int, int]]
    """
    block_count = _count_blocks(copy_length)
    edges = [_get_block_edges(copy_length, block_count, index) for index in range(block_count)]

    # Start at the last copy that begins at or before the range
    first_copy = origin + (start - origin) // copy_length * copy_length
    return [(index, copy_start + block_start)
            for copy_start in range(first_copy, end, copy_length)
            for index, (block_start, block_end) in enumerate(edges)
            if copy_start + block_end > start and copy_start + block_start < end]
