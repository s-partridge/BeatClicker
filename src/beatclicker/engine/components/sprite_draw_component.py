"""
Drawable for a sprite.

Classes:
    SpriteDrawComponent: DrawComponent that draws a tinted, outlined sprite
"""

from __future__ import annotations

import math

import pygame

from beatclicker.engine.components.draw_component import DrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.sprite import WHITE, Sprite

X_AXIS = Vec2(1.0, 0.0)
Y_AXIS = Vec2(0.0, 1.0)


class SpriteDrawComponent(DrawComponent):
    """
    DrawComponent that draws a tinted, outlined sprite.

    The sprite moves, turns, and scales with its owner, but cannot be mirrored or
    slanted. It is not drawn when it is off screen.

    Sizes are rounded to whole pixels, and angles to whole degrees, so that the
    sprite's finished images can be used again. A new image is made only when one
    of those changes, or the color or outline does. Something that turns
    constantly therefore needs a new image in most frames.

    Instance Variables
    ==================

    :ivar _sprite: What to draw, which other components may share
    :vartype _sprite: Sprite
    :ivar _color: Color that the sprite is multiplied by
    :vartype _color: tuple[int, int, int]
    :ivar _outline_color: Outline color, or None for no outline
    :vartype _outline_color: tuple[int, int, int] or None
    :ivar _outline_width: Width of the outline in pixels
    :vartype _outline_width: int
    """

    def __init__(self, transform: TransformComponent, sprite: Sprite,
                 color: tuple[int, int, int] = WHITE,
                 outline_color: tuple[int, int, int] | None = None, outline_width: int = 1,
                 layer: int = 0) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform
        :type transform: TransformComponent
        :param sprite: What to draw
        :type sprite: Sprite
        :param color: Color to multiply the sprite by. Defaults to white, which
                      leaves it as it is.
        :type color: tuple[int, int, int]
        :param outline_color: Outline color, or None for no outline. Defaults to
                              None.
        :type outline_color: tuple[int, int, int] or None
        :param outline_width: Width of the outline in pixels. Defaults to 1.
        :type outline_width: int
        :param layer: Draw order among drawables. Defaults to 0.
        :type layer: int
        """
        super().__init__(transform, layer)
        self._sprite: Sprite = sprite
        self._color: tuple[int, int, int] = color
        self._outline_color: tuple[int, int, int] | None = outline_color
        self._outline_width: int = outline_width

    @property
    def color(self) -> tuple[int, int, int]:
        """
        Get or set the color that the sprite is multiplied by.

        :returns: The color
        :rtype: tuple[int, int, int]
        """
        return self._color

    @color.setter
    def color(self, color: tuple[int, int, int]) -> None:
        if color != self._color:
            self._color = color
            self._mark_changed()

    def set_outline(self, color: tuple[int, int, int] | None, width: int = 1) -> None:
        """
        Replace the outline.

        :param color: Outline color, or None for no outline
        :type color: tuple[int, int, int] or None
        :param width: Width of the outline in pixels. Defaults to 1.
        :type width: int
        """
        if (color, width) != (self._outline_color, self._outline_width):
            self._outline_color = color
            self._outline_width = width
            self._mark_changed()

    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Copy the finished image to the surface.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from local space to screen pixels
        :type local_to_screen: Affine2D
        """
        sprite = self._sprite
        center = local_to_screen.transform_point(sprite.center)
        across = local_to_screen.transform_vector(X_AXIS)
        up = local_to_screen.transform_vector(Y_AXIS)
        width = max(1, round(sprite.size.x * math.hypot(across.x, across.y)))
        height = max(1, round(sprite.size.y * math.hypot(up.x, up.y)))

        # Half the sum of the sides is further than any corner, however it is turned
        reach = (width + height) / 2.0 + self._outline_width
        clip = surface.get_clip()
        if not (clip.left - reach < center.x < clip.right + reach
                and clip.top - reach < center.y < clip.bottom + reach):
            return

        # Screen y goes down, so a counterclockwise turn makes it negative
        angle = round(math.degrees(math.atan2(-across.y, across.x))) % 360
        image = sprite.get_image((width, height), angle, self._color,
                                 self._outline_color, self._outline_width)
        image_width, image_height = image.get_size()
        surface.blit(image, (round(center.x - image_width / 2.0),
                             round(center.y - image_height / 2.0)),
                     special_flags=pygame.BLEND_PREMULTIPLIED)
