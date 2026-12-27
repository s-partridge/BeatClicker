"""
Kept image of the parts of a scene that rarely change.

Classes:
    Backdrop: Draws static drawables, reusing the last frame where it can
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Sequence

import pygame

from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

if TYPE_CHECKING:
    from beatclicker.engine.components.draw_component import DrawComponent

# How far the image may be stretched or shrunk while zooming before it is
# redrawn. Higher values redraw less often but look softer.
MAX_STRETCH = 1.1

# How far the image extends past each side of the surface, as a fraction of the
# surface's size. This is what zooming out reveals between redraws. At half of
# what MAX_STRETCH allows on each side, zooming out around the center reaches
# both limits together.
EXTRA_FRACTION = 0.05


class Backdrop:
    """
    Draws static drawables, reusing the last frame where it can.

    Keeps an image slightly larger than the surface it draws onto. What each
    frame costs depends on what changed since the last one:

    - Nothing: the image is copied to the surface.
    - The view moved by whole pixels: the image slides over, and only the
      areas it no longer covers are drawn.
    - The view is zooming: the image is stretched to match. The whole image is
      redrawn each time the zoom has changed by MAX_STRETCH or the image no
      longer covers the surface, and once more when zooming stops. The view is
      therefore slightly soft while it zooms, and sharp when it is still.
    - Anything else, including rotating or a change to a drawable: the whole
      image is redrawn.

    The view passed to draw() should have its translation snapped to whole
    pixels (Affine2D.snap_translation()). Without that, panning would redraw the
    whole image each frame.

    Instance Variables
    ==================

    :ivar _image: The kept image, or None before the first draw
    :vartype _image: pygame.Surface or None
    :ivar _extra: How far the image extends past the surface on the left and
                  right, and on the top and bottom, in pixels
    :vartype _extra: tuple[int, int]
    :ivar _scratch: Where areas are drawn before being copied to the image, or
                    None before the first draw
    :vartype _scratch: pygame.Surface or None
    :ivar _contents: Everything but the view that the image depends on
    :vartype _contents: tuple[Any, ...] or None
    :ivar _view: The transform from world points to pixels of the image
    :vartype _view: Affine2D
    :ivar _last_view: The world-to-screen transform of the last frame, which
                      the image may have been stretched to match
    :vartype _last_view: Affine2D
    """

    def __init__(self) -> None:
        """
        Initialize with no image.
        """
        self._image: pygame.Surface | None = None
        self._extra: tuple[int, int] = (0, 0)
        self._scratch: pygame.Surface | None = None
        self._contents: tuple[Any, ...] | None = None
        self._view: Affine2D = Affine2D.identity()
        self._last_view: Affine2D = Affine2D.identity()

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
        width, height = surface.get_size()
        self._extra = (math.ceil(width * EXTRA_FRACTION), math.ceil(height * EXTRA_FRACTION))
        image_size = (width + 2 * self._extra[0], height + 2 * self._extra[1])
        if self._image is None or self._image.get_size() != image_size:
            # Matching the surface's pixel format makes copying to it fast
            self._image = pygame.Surface(image_size, 0, surface)
            self._contents = None

        contents = (background_color,
                    [(drawable, drawable.appearance) for drawable in drawables])
        is_zooming = not _has_same_scale(world_to_screen, self._last_view)
        self._last_view = world_to_screen
        if (contents == self._contents and is_zooming
                and self._draw_stretched(surface, world_to_screen)):
            return

        world_to_image = Affine2D.from_translation(
            Vec2(float(self._extra[0]), float(self._extra[1]))) @ world_to_screen
        for area in self._get_outdated_areas(contents, world_to_image):
            self._draw_area(area, drawables, world_to_image, background_color)
        self._contents = contents
        self._view = world_to_image
        surface.blit(self._image, (0, 0), (*self._extra, width, height))

    def _draw_stretched(self, surface: pygame.Surface, world_to_screen: Affine2D) -> bool:
        """
        Draw the image stretched to match a zoomed view, if it can be.

        Leaves the image as it was, so that stretching it again next frame does
        not add to the softness.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param world_to_screen: The new world-to-screen transform
        :type world_to_screen: Affine2D
        :returns: False if nothing was drawn, because the view differs by more
                  than MAX_STRETCH or the image would not cover the surface
        :rtype: bool
        """
        stretch = _get_stretch(self._view, world_to_screen)
        if stretch is None or not 1.0 / MAX_STRETCH <= stretch <= MAX_STRETCH:
            return False

        # A point on the image lands at its position times the stretch, plus
        # this offset
        offset = Vec2(world_to_screen.tx - self._view.tx * stretch,
                      world_to_screen.ty - self._view.ty * stretch)

        # Find the part of the image that lands on the surface, and scale only that
        width, height = surface.get_size()
        left, top = math.floor(-offset.x / stretch), math.floor(-offset.y / stretch)
        right = math.ceil((width - offset.x) / stretch)
        bottom = math.ceil((height - offset.y) / stretch)
        source_area = pygame.Rect(left, top, right - left, bottom - top)
        if not self._image.get_rect().contains(source_area):
            return False

        x, y = round(left * stretch + offset.x), round(top * stretch + offset.y)
        size = (round(right * stretch + offset.x) - x, round(bottom * stretch + offset.y) - y)
        surface.blit(pygame.transform.smoothscale(self._image.subsurface(source_area), size),
                     (x, y))
        return True

    def _draw_area(self, area: pygame.Rect, drawables: Sequence[DrawComponent],
                   world_to_image: Affine2D, background_color: tuple[int, int, int]) -> None:
        """
        Redraw one area of the image.

        :param area: The area, in pixels of the image
        :type area: pygame.Rect
        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param world_to_image: Transform from world points to pixels of the image
        :type world_to_image: Affine2D
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        """
        # Drawing can be inexact near the edge of a clip area, so draw a larger
        # area somewhere else and copy only its middle
        margin = max(drawable.get_clip_margin(world_to_image) for drawable in drawables)
        width, height = area.width + 2 * margin, area.height + 2 * margin
        if (self._scratch is None or self._scratch.get_width() < width
                or self._scratch.get_height() < height):
            self._scratch = pygame.Surface((width, height), 0, self._image)

        scratch = self._scratch
        scratch.set_clip((0, 0, width, height))
        scratch.fill(background_color)
        image_to_scratch = Affine2D.from_translation(
            Vec2(float(margin - area.left), float(margin - area.top)))
        for drawable in drawables:
            drawable.draw(scratch, image_to_scratch @ world_to_image)
        self._image.blit(scratch, area.topleft, (margin, margin, area.width, area.height))

    def _get_outdated_areas(self, contents: tuple[Any, ...],
                            world_to_image: Affine2D) -> list[pygame.Rect]:
        """
        Reuse as much of the image as possible, and find what must be redrawn.

        If the view only moved, slides the image to match.

        :param contents: Everything but the view that the image depends on
        :type contents: tuple[Any, ...]
        :param world_to_image: The new transform from world points to pixels of
                               the image
        :type world_to_image: Affine2D
        :returns: The areas of the image to redraw, in pixels
        :rtype: list[pygame.Rect]
        """
        whole_image = self._image.get_rect()
        if contents != self._contents:
            return [whole_image]
        if world_to_image == self._view:
            return []

        old, new = self._view, world_to_image
        dx, dy = new.tx - old.tx, new.ty - old.ty
        width, height = whole_image.size
        if (not _has_same_scale(new, old) or not dx.is_integer() or not dy.is_integer()
                or abs(dx) >= width or abs(dy) >= height):
            return [whole_image]

        self._image.scroll(int(dx), int(dy))
        return _get_uncovered_areas(whole_image, whole_image.move(int(dx), int(dy)))


def _has_same_scale(first: Affine2D, second: Affine2D) -> bool:
    """
    Check whether two views have the same zoom and rotation.

    :param first: A world-to-screen transform
    :type first: Affine2D
    :param second: Another world-to-screen transform
    :type second: Affine2D
    :returns: True if they differ only by their translation, if at all
    :rtype: bool
    """
    return (first.a, first.b, first.c, first.d) == (second.a, second.b, second.c, second.d)


def _get_stretch(old: Affine2D, new: Affine2D) -> float | None:
    """
    Find how many times larger one view is than another.

    :param old: The view to compare to, as a world-to-screen transform
    :type old: Affine2D
    :param new: The new view
    :type new: Affine2D
    :returns: The ratio of their zooms, or None if they also differ in some
              other way, such as rotation
    :rtype: float or None
    """
    ratio = new.get_determinant() / old.get_determinant() if old.get_determinant() != 0.0 else 0.0
    if ratio <= 0.0:
        return None
    # The determinant is the change in area, which is the square of the zoom
    stretch = math.sqrt(ratio)
    tolerance = 1e-9 * max(abs(new.a), abs(new.b))
    is_uniform = all(math.isclose(old_value * stretch, new_value, abs_tol=tolerance)
                     for old_value, new_value in [(old.a, new.a), (old.b, new.b),
                                                  (old.c, new.c), (old.d, new.d)])
    return stretch if is_uniform else None


def _get_uncovered_areas(whole: pygame.Rect, covered: pygame.Rect) -> list[pygame.Rect]:
    """
    Get the parts of a rectangle that another rectangle does not cover.

    :param whole: The rectangle
    :type whole: pygame.Rect
    :param covered: What covers it. May extend outside it.
    :type covered: pygame.Rect
    :returns: Up to four rectangles that do not overlap: full-height ones on
              the left and right, then ones above and below what is covered
    :rtype: list[pygame.Rect]
    """
    covered = covered.clip(whole)
    areas = [
        pygame.Rect(whole.left, whole.top, covered.left - whole.left, whole.height),
        pygame.Rect(covered.right, whole.top, whole.right - covered.right, whole.height),
        pygame.Rect(covered.left, whole.top, covered.width, covered.top - whole.top),
        pygame.Rect(covered.left, covered.bottom, covered.width, whole.bottom - covered.bottom),
    ]
    return [area for area in areas if area.width > 0 and area.height > 0]
