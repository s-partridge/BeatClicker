"""
Kept image of the parts of a scene that rarely change.

Classes:
    Backdrop: Draws static drawables, reusing the last frame where it can
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

import pygame

from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

if TYPE_CHECKING:
    from beatclicker.engine.components.draw_component import DrawComponent


class Backdrop:
    """
    Draws static drawables, reusing the last frame where it can.

    Keeps an image the size of the surface it draws onto. What each frame costs
    depends on what changed since the last one:

    - Nothing: the image is copied to the surface.
    - The view moved by whole pixels: the image slides over, and only the
      areas that came into view are drawn.
    - Anything else, including zooming, rotating, or a change to a drawable:
      the whole image is redrawn.

    The view passed to draw() should have its translation snapped to whole
    pixels (Affine2D.snap_translation()). Without that, panning would redraw the
    whole image each frame.

    Instance Variables
    ==================

    :ivar _image: The kept image, or None before the first draw
    :vartype _image: pygame.Surface or None
    :ivar _scratch: Where areas are drawn before being copied to the image, or
                    None before the first draw
    :vartype _scratch: pygame.Surface or None
    :ivar _contents: Everything but the view that the image depends on
    :vartype _contents: tuple[Any, ...] or None
    :ivar _view: The world-to-screen transform the image was drawn with
    :vartype _view: Affine2D
    """

    def __init__(self) -> None:
        """
        Initialize with no image.
        """
        self._image: pygame.Surface | None = None
        self._scratch: pygame.Surface | None = None
        self._contents: tuple[Any, ...] | None = None
        self._view: Affine2D = Affine2D.identity()

    def draw(self, surface: pygame.Surface, drawables: Sequence[DrawComponent],
             world_to_screen: Affine2D, background_color: tuple[int, int, int]) -> None:
        """
        Cover a surface with the background color and the drawables.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param world_to_screen: The camera's world-to-screen transform
        :type world_to_screen: Affine2D
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        """
        if self._image is None or self._image.get_size() != surface.get_size():
            # Matching the surface's pixel format makes copying to it fast
            self._image = pygame.Surface(surface.get_size(), 0, surface)
            self._contents = None

        contents = (background_color,
                    [(drawable, drawable.appearance) for drawable in drawables])
        for area in self._get_outdated_areas(contents, world_to_screen):
            self._draw_area(area, drawables, world_to_screen, background_color)

        self._contents = contents
        self._view = world_to_screen
        surface.blit(self._image, (0, 0))

    def _draw_area(self, area: pygame.Rect, drawables: Sequence[DrawComponent],
                   world_to_screen: Affine2D, background_color: tuple[int, int, int]) -> None:
        """
        Redraw one area of the image.

        :param area: The area, in pixels
        :type area: pygame.Rect
        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param world_to_screen: The camera's world-to-screen transform
        :type world_to_screen: Affine2D
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        """
        # Drawing can be inexact near the edge of a clip area, so draw a larger
        # area somewhere else and copy only its middle
        margin = max(drawable.get_clip_margin(world_to_screen) for drawable in drawables)
        width, height = area.width + 2 * margin, area.height + 2 * margin
        if (self._scratch is None or self._scratch.get_width() < width
                or self._scratch.get_height() < height):
            self._scratch = pygame.Surface((width, height), 0, self._image)

        scratch = self._scratch
        scratch.set_clip((0, 0, width, height))
        scratch.fill(background_color)
        screen_to_scratch = Affine2D.from_translation(
            Vec2(float(margin - area.left), float(margin - area.top)))
        for drawable in drawables:
            drawable.draw(scratch, screen_to_scratch @ world_to_screen)
        self._image.blit(scratch, area.topleft, (margin, margin, area.width, area.height))

    def _get_outdated_areas(self, contents: tuple[Any, ...],
                            world_to_screen: Affine2D) -> list[pygame.Rect]:
        """
        Reuse as much of the image as possible, and find what must be redrawn.

        If the view only moved, slides the image to match.

        :param contents: Everything but the view that the image depends on
        :type contents: tuple[Any, ...]
        :param world_to_screen: The new world-to-screen transform
        :type world_to_screen: Affine2D
        :returns: The areas of the image to redraw, in pixels
        :rtype: list[pygame.Rect]
        """
        whole_image = self._image.get_rect()
        if contents != self._contents:
            return [whole_image]
        if world_to_screen == self._view:
            return []

        old, new = self._view, world_to_screen
        dx, dy = new.tx - old.tx, new.ty - old.ty
        only_moved = (new.a, new.b, new.c, new.d) == (old.a, old.b, old.c, old.d)
        width, height = whole_image.size
        if (not only_moved or not dx.is_integer() or not dy.is_integer()
                or abs(dx) >= width or abs(dy) >= height):
            return [whole_image]

        dx, dy = int(dx), int(dy)
        self._image.scroll(dx, dy)

        # Moving right uncovers a band on the left, and so on. The bands meet
        # in one corner, so the horizontal one leaves out the vertical one.
        areas = []
        if dx != 0:
            areas.append(pygame.Rect(0 if dx > 0 else width + dx, 0, abs(dx), height))
        if dy != 0:
            areas.append(pygame.Rect(max(dx, 0), 0 if dy > 0 else height + dy,
                                     width - abs(dx), abs(dy)))
        return areas
