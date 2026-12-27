"""
Kept image of the parts of a scene that rarely change.

Classes:
    Backdrop: Draws static drawables, reusing earlier frames where it can
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Sequence

import pygame

from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

if TYPE_CHECKING:
    from beatclicker.engine.components.draw_component import DrawComponent

# How far the image may be stretched or shrunk while zooming before a new one
# is started. Higher values redraw less often but look softer.
MAX_STRETCH = 1.1

# Number of frames that drawing a new image is spread over while zooming.
# Higher values make each frame cheaper, but take longer to become sharp.
SLICE_COUNT = 6

# How far images extend past each side of the surface, as a fraction of the
# surface's size. This is what zooming out reveals first.
EXTRA_FRACTION = 0.05

# How much larger than needed to make the surface that areas are drawn on, in
# pixels
SCRATCH_HEADROOM = 200

# The same, for the surface that images are stretched onto. Stretched images
# extend past the screen by no more than a few pixels.
STRETCHED_HEADROOM = 16


@dataclass
class _KeptImage:
    """
    An image of the scene.

    :ivar surface: The image's pixels
    :vartype surface: pygame.Surface
    :ivar view: Transform from world points to pixels of the image
    :vartype view: Affine2D
    :ivar missing: Areas that have not been drawn yet, in pixels of the image
    :vartype missing: list[pygame.Rect]
    """

    surface: pygame.Surface
    view: Affine2D
    missing: list[pygame.Rect] = field(default_factory=list)


class Backdrop:
    """
    Draws static drawables, reusing earlier frames where it can.

    Keeps an image slightly larger than the surface it draws onto. What each
    frame costs depends on what changed since the last one:

    - Nothing: the image is copied to the surface.
    - The view moved by whole pixels: the image slides over, and only the
      areas it no longer covers are drawn.
    - The view is zooming: the image is stretched to match. Once the zoom has
      changed by MAX_STRETCH, or has stopped, a new image is drawn, one slice
      each frame, and replaces the old one when it is finished. The view is
      therefore slightly soft while it zooms and for a moment after.
    - Anything else, including rotating or a change to a drawable: the whole
      image is redrawn at once.

    When zooming out quickly, the edges that the image does not reach are
    filled from the widest view seen since the scene last changed, and beyond
    that with the background color, until the next image is finished.

    The view passed to draw() should have its translation snapped to whole
    pixels (Affine2D.snap_translation()). Without that, panning would redraw the
    whole image each frame.

    Instance Variables
    ==================

    :ivar _contents: Everything but the view that the images depend on
    :vartype _contents: tuple[Any, ...] or None
    :ivar _image: The current image, or None if there is none to reuse
    :vartype _image: _KeptImage or None
    :ivar _next_image: The image that will replace it, while it is being drawn
    :vartype _next_image: _KeptImage or None
    :ivar _wide_image: An earlier image with a wider view than the current one
    :vartype _wide_image: _KeptImage or None
    :ivar _spare_surfaces: Surfaces of images no longer in use, for new images
    :vartype _spare_surfaces: list[pygame.Surface]
    :ivar _extra: How far images extend past the surface on the left and right,
                  and on the top and bottom, in pixels
    :vartype _extra: tuple[int, int]
    :ivar _scratch: Where areas are drawn before being copied to an image, or
                    None before the first draw
    :vartype _scratch: pygame.Surface or None
    :ivar _stretched: Where images are stretched before being copied to the
                      surface, or None before the first time
    :vartype _stretched: pygame.Surface or None
    :ivar _last_view: The view of the last frame
    :vartype _last_view: Affine2D
    """

    def __init__(self) -> None:
        """
        Initialize with no images.
        """
        self._contents: tuple[Any, ...] | None = None
        self._image: _KeptImage | None = None
        self._next_image: _KeptImage | None = None
        self._wide_image: _KeptImage | None = None
        self._spare_surfaces: list[pygame.Surface] = []
        self._extra: tuple[int, int] = (0, 0)
        self._scratch: pygame.Surface | None = None
        self._stretched: pygame.Surface | None = None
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
        contents = (surface.get_size(), background_color,
                    [(drawable, drawable.appearance) for drawable in drawables])
        if contents != self._contents:
            self._contents = contents
            self._image = self._next_image = self._wide_image = None
            # The surface may have changed size
            self._spare_surfaces.clear()

        width, height = surface.get_size()
        self._extra = (math.ceil(width * EXTRA_FRACTION), math.ceil(height * EXTRA_FRACTION))
        view = Affine2D.from_translation(
            Vec2(float(self._extra[0]), float(self._extra[1]))) @ world_to_screen
        has_stopped = _has_same_scale(view, self._last_view)
        self._last_view = view

        self._update_images(surface, drawables, view, background_color, has_stopped)
        self._show(surface, view, background_color)

    def _update_images(self, surface: pygame.Surface, drawables: Sequence[DrawComponent],
                       view: Affine2D, background_color: tuple[int, int, int],
                       has_stopped: bool) -> None:
        """
        Bring the images up to date with the view, or closer to it.

        Afterward, the current image either matches the view or can be
        stretched to match it.

        :param surface: The surface the images will be shown on
        :type surface: pygame.Surface
        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param view: Transform from world points to pixels of a new image
        :type view: Affine2D
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        :param has_stopped: Whether the zoom is the same as in the last frame
        :type has_stopped: bool
        """
        if self._image is not None and not _has_same_scale(self._image.view, view):
            stretch = _get_stretch(self._image.view, view)
            if stretch is None:
                # The view rotated, which stretching cannot show
                self._image = self._next_image = self._wide_image = None
            else:
                self._choose_next_image(surface, view, stretch, has_stopped)
                self._draw_next_slice(drawables, background_color)

        if self._image is not None and _has_same_scale(self._image.view, view):
            self._next_image = None
            self._image = self._slide(self._image, view)

        if self._image is None:
            self._image = self._make_image(surface, view, 1)
        for area in self._image.missing:
            self._draw_area(self._image, area, drawables, background_color)
        self._image.missing.clear()

    def _choose_next_image(self, surface: pygame.Surface, view: Affine2D, stretch: float,
                           has_stopped: bool) -> None:
        """
        Start drawing a new image, if one is needed and none is being drawn.

        :param surface: The surface the image will be shown on
        :type surface: pygame.Surface
        :param view: Transform from world points to pixels of a new image
        :type view: Affine2D
        :param stretch: How many times larger the view is than the current image
        :type stretch: float
        :param has_stopped: Whether the zoom is the same as in the last frame
        :type has_stopped: bool
        """
        # While zooming continues, an image is finished even if the zoom has
        # moved on, or a fast zoom would never finish one. Once it stops, only
        # an image with the final zoom is of use.
        if (self._next_image is not None and has_stopped
                and not _has_same_scale(self._next_image.view, view)):
            self._spare_surfaces.append(self._next_image.surface)
            self._next_image = None

        is_too_stretched = not 1.0 / MAX_STRETCH <= stretch <= MAX_STRETCH
        is_too_small = not _covers(self._image, view, self._extra, surface.get_size())
        if self._next_image is None and (has_stopped or is_too_stretched or is_too_small):
            self._next_image = self._make_image(surface, view, SLICE_COUNT)

    def _draw_next_slice(self, drawables: Sequence[DrawComponent],
                         background_color: tuple[int, int, int]) -> None:
        """
        Draw one slice of the next image, if there is one. Makes it the current
        image once it is finished.

        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        """
        if self._next_image is None:
            return
        self._draw_area(self._next_image, self._next_image.missing.pop(0), drawables,
                        background_color)
        if self._next_image.missing:
            return

        # A smaller scale shows more of the world. Of the current image and the
        # wide one, keep whichever shows more, and reuse the other's surface.
        if self._wide_image is None:
            self._wide_image = self._image
        elif _get_scale(self._image.view) < _get_scale(self._wide_image.view):
            self._spare_surfaces.append(self._wide_image.surface)
            self._wide_image = self._image
        else:
            self._spare_surfaces.append(self._image.surface)
        self._image = self._next_image
        self._next_image = None

    def _make_image(self, surface: pygame.Surface, view: Affine2D, slice_count: int) -> _KeptImage:
        """
        Make an image with nothing drawn yet.

        :param surface: The surface the image will be shown on
        :type surface: pygame.Surface
        :param view: Transform from world points to pixels of the image
        :type view: Affine2D
        :param slice_count: Number of areas to divide the image into
        :type slice_count: int
        :returns: The image
        :rtype: _KeptImage
        """
        width = surface.get_width() + 2 * self._extra[0]
        height = surface.get_height() + 2 * self._extra[1]
        edges = [height * index // slice_count for index in range(slice_count + 1)]
        slices = [pygame.Rect(0, top, width, bottom - top)
                  for top, bottom in zip(edges, edges[1:]) if bottom > top]
        # Creating a surface this large takes long enough to notice, so reuse one
        # if possible. Matching the target's pixel format makes copying fast.
        if self._spare_surfaces:
            return _KeptImage(self._spare_surfaces.pop(), view, slices)
        return _KeptImage(pygame.Surface((width, height), 0, surface), view, slices)

    def _slide(self, image: _KeptImage, view: Affine2D) -> _KeptImage | None:
        """
        Slide an image to match a view with the same scale.

        :param image: The image
        :type image: _KeptImage
        :param view: Transform from world points to pixels, for the new view
        :type view: Affine2D
        :returns: The image, now missing the areas that came into view, or None
                  if none of it can be reused
        :rtype: _KeptImage or None
        """
        dx, dy = view.tx - image.view.tx, view.ty - image.view.ty
        whole_image = image.surface.get_rect()
        if (not dx.is_integer() or not dy.is_integer()
                or abs(dx) >= whole_image.width or abs(dy) >= whole_image.height):
            return None
        if dx != 0.0 or dy != 0.0:
            image.surface.scroll(int(dx), int(dy))
            image.view = view
            image.missing += _get_uncovered_areas(whole_image, whole_image.move(int(dx), int(dy)))
        return image

    def _draw_area(self, image: _KeptImage, area: pygame.Rect, drawables: Sequence[DrawComponent],
                   background_color: tuple[int, int, int]) -> None:
        """
        Draw one area of an image.

        :param image: The image
        :type image: _KeptImage
        :param area: The area, in pixels of the image
        :type area: pygame.Rect
        :param drawables: The static drawables, in draw order
        :type drawables: Sequence[DrawComponent]
        :param background_color: Color drawn behind everything
        :type background_color: tuple[int, int, int]
        """
        # Drawing can be inexact near the edge of a clip area, so draw a larger
        # area somewhere else and copy only its middle
        margin = max(drawable.get_clip_margin(image.view) for drawable in drawables)
        width = image.surface.get_width() + 2 * margin
        height = image.surface.get_height() + 2 * margin
        if (self._scratch is None or self._scratch.get_width() < width
                or self._scratch.get_height() < height):
            # Margins grow as the view zooms in. Make room for more than is
            # needed now, so that zooming does not make a new surface each time.
            self._scratch = pygame.Surface((width + SCRATCH_HEADROOM, height + SCRATCH_HEADROOM),
                                           0, image.surface)

        # Every area of an image is drawn with the same transform, so that
        # drawables can reuse what they computed for the last one
        view = Affine2D.from_translation(Vec2(float(margin), float(margin))) @ image.view
        area_in_scratch = area.move(margin, margin)
        self._scratch.set_clip(area_in_scratch.inflate(2 * margin, 2 * margin))
        self._scratch.fill(background_color)
        for drawable in drawables:
            drawable.draw(self._scratch, view)
        image.surface.blit(self._scratch, area.topleft, area_in_scratch)

    def _show(self, surface: pygame.Surface, view: Affine2D,
              background_color: tuple[int, int, int]) -> None:
        """
        Cover a surface with the current image, stretching it if needed.

        :param surface: The surface
        :type surface: pygame.Surface
        :param view: Transform from world points to pixels of an image that
                     would match the view exactly
        :type view: Affine2D
        :param background_color: Color for areas that no image covers
        :type background_color: tuple[int, int, int]
        """
        if _has_same_scale(self._image.view, view):
            surface.blit(self._image.surface, (0, 0), (*self._extra, *surface.get_size()))
            return

        whole_surface = surface.get_rect()
        covered = self._draw_stretched(surface, whole_surface, self._image, view, is_smooth=True)
        for area in _get_uncovered_areas(whole_surface, covered):
            surface.fill(background_color, area)
            if self._wide_image is not None:
                # This shows only at the edges and only while moving quickly, so
                # it uses the faster and rougher kind of scaling
                self._draw_stretched(surface, area, self._wide_image, view, is_smooth=False)

    def _draw_stretched(self, surface: pygame.Surface, target_area: pygame.Rect,
                        image: _KeptImage, view: Affine2D, is_smooth: bool) -> pygame.Rect:
        """
        Fill an area of a surface from an image, stretched to match a view.

        :param surface: The surface
        :type surface: pygame.Surface
        :param target_area: The area of the surface to fill
        :type target_area: pygame.Rect
        :param image: The image
        :type image: _KeptImage
        :param view: Transform from world points to pixels of an image that
                     would match the view exactly
        :type view: Affine2D
        :param is_smooth: Whether to scale smoothly, which is slower
        :type is_smooth: bool
        :returns: The part of the area that the image covered. It may be empty.
        :rtype: pygame.Rect
        """
        nothing = pygame.Rect(target_area.topleft, (0, 0))
        source_area = _get_visible_area(image, view, self._extra, target_area)
        source_area = source_area.clip(image.surface.get_rect())
        if source_area.width == 0 or source_area.height == 0:
            return nothing

        stretch, offset = _get_placement(image, view, self._extra)
        left = round(source_area.left * stretch + offset.x)
        top = round(source_area.top * stretch + offset.y)
        width = round(source_area.right * stretch + offset.x) - left
        height = round(source_area.bottom * stretch + offset.y) - top
        if width <= 0 or height <= 0:
            return nothing

        # Scaling into part of a surface that is kept avoids creating one the
        # size of the screen every frame
        if (self._stretched is None or self._stretched.get_width() < width
                or self._stretched.get_height() < height):
            self._stretched = pygame.Surface((width + STRETCHED_HEADROOM,
                                              height + STRETCHED_HEADROOM), 0, surface)
        scaled = self._stretched.subsurface((0, 0, width, height))
        scale = pygame.transform.smoothscale if is_smooth else pygame.transform.scale
        scale(image.surface.subsurface(source_area), (width, height), scaled)

        covered = pygame.Rect(left, top, width, height).clip(target_area)
        surface.blit(scaled, covered, covered.move(-left, -top))
        return covered


def _get_placement(image: _KeptImage, view: Affine2D,
                   extra: tuple[int, int]) -> tuple[float, Vec2]:
    """
    Get where an image lands on the surface when stretched to match a view.

    :param image: The image
    :type image: _KeptImage
    :param view: Transform from world points to pixels of an image that would
                 match the view exactly
    :type view: Affine2D
    :param extra: How far images extend past the surface's left and top
    :type extra: tuple[int, int]
    :returns: (stretch, offset). A pixel of the image lands at its position
              times the stretch, plus the offset.
    :rtype: tuple[float, Vec2]
    """
    stretch = _get_scale(view) / _get_scale(image.view)
    return stretch, Vec2(view.tx - extra[0] - image.view.tx * stretch,
                         view.ty - extra[1] - image.view.ty * stretch)


def _get_visible_area(image: _KeptImage, view: Affine2D, extra: tuple[int, int],
                      target_area: pygame.Rect) -> pygame.Rect:
    """
    Get the area of an image that would cover an area of the surface when
    stretched to match a view. It may extend past the image.

    :param image: The image
    :type image: _KeptImage
    :param view: Transform from world points to pixels of an image that would
                 match the view exactly
    :type view: Affine2D
    :param extra: How far images extend past the surface's left and top
    :type extra: tuple[int, int]
    :param target_area: The area of the surface
    :type target_area: pygame.Rect
    :returns: The area, in pixels of the image
    :rtype: pygame.Rect
    """
    stretch, offset = _get_placement(image, view, extra)
    left = math.floor((target_area.left - offset.x) / stretch)
    top = math.floor((target_area.top - offset.y) / stretch)
    right = math.ceil((target_area.right - offset.x) / stretch)
    bottom = math.ceil((target_area.bottom - offset.y) / stretch)
    return pygame.Rect(left, top, right - left, bottom - top)


def _covers(image: _KeptImage, view: Affine2D, extra: tuple[int, int],
            surface_size: tuple[int, int]) -> bool:
    """
    Check whether an image covers the surface when stretched to match a view.

    :param image: The image
    :type image: _KeptImage
    :param view: Transform from world points to pixels of an image that would
                 match the view exactly
    :type view: Affine2D
    :param extra: How far images extend past the surface's left and top
    :type extra: tuple[int, int]
    :param surface_size: Width and height of the surface
    :type surface_size: tuple[int, int]
    :returns: True if it reaches every edge of the surface
    :rtype: bool
    """
    area = _get_visible_area(image, view, extra, pygame.Rect((0, 0), surface_size))
    return bool(image.surface.get_rect().contains(area))


def _has_same_scale(first: Affine2D, second: Affine2D) -> bool:
    """
    Check whether two views have the same zoom and rotation.

    :param first: A view
    :type first: Affine2D
    :param second: Another view
    :type second: Affine2D
    :returns: True if they differ only by their translation, if at all
    :rtype: bool
    """
    return (first.a, first.b, first.c, first.d) == (second.a, second.b, second.c, second.d)


def _get_scale(view: Affine2D) -> float:
    """
    Get how many pixels a world unit covers in a view.

    :param view: The view
    :type view: Affine2D
    :returns: Pixels per world unit
    :rtype: float
    """
    # The determinant is the change in area, which is the square of the scale
    return math.sqrt(abs(view.get_determinant()))


def _get_stretch(old: Affine2D, new: Affine2D) -> float | None:
    """
    Find how many times larger one view is than another.

    :param old: The view to compare to
    :type old: Affine2D
    :param new: The new view
    :type new: Affine2D
    :returns: The ratio of their scales, or None if they also differ in some
              other way, such as rotation
    :rtype: float or None
    """
    if _get_scale(old) == 0.0 or _get_scale(new) == 0.0:
        return None
    stretch = _get_scale(new) / _get_scale(old)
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
