"""
Base class for anything drawn in the world.

Classes:
    DrawComponent: Component that draws its owner in world units
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, final

from beatclicker.engine.component import Component
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D

if TYPE_CHECKING:
    import pygame


class DrawComponent(Component, ABC):
    """
    Component that draws its owner in world units.

    A DrawComponent receives its owner's transform when it is created. On set
    up, it registers with the rendering System by publishing draw_register;
    on tear down, it publishes draw_unregister. The rendering System draws
    registered, visible drawables in layer order, lowest first.

    Subclasses implement _on_draw(). They describe geometry in the owner's
    local space, in world units, and pass it through the supplied
    local-to-screen transform to get pixels.

    Static Drawables
    ================

    A drawable that rarely changes, such as a board or scenery, should be
    static. The rendering System keeps an image of static drawables instead of
    drawing them every frame. Everything static must be on layers below
    everything that is not, or it is drawn every frame anyway.

    A static drawable may be asked to draw only part of the screen, by setting
    the surface's clip area. _on_draw() should skip geometry outside
    surface.get_clip(), and must draw the same pixels whatever the clip area
    is. Use Affine2D.transform_points_to_pixels() to round points.

    pygame draws a line that crosses the edge of the clip area up to a pixel
    off. A drawable with lines overrides get_clip_margin() to say how far inside
    the clip area this can reach.

    Moving the owner, or changing visible, is noticed automatically. A subclass
    must call _mark_changed() whenever anything else changes how it looks.

    Instance Variables
    ==================

    :ivar visible: When False, draw() does nothing
    :vartype visible: bool
    :ivar _transform: The owner's transform
    :vartype _transform: TransformComponent
    :ivar _layer: Draw order among drawables; lower layers draw first
    :vartype _layer: int
    :ivar _is_static: Whether the drawable rarely changes
    :vartype _is_static: bool
    :ivar _revision: Number of times the drawable has been marked as changed
    :vartype _revision: int
    """

    def __init__(self, transform: TransformComponent, layer: int = 0,
                 is_static: bool = False) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform, which places local geometry
                          in the world
        :type transform: TransformComponent
        :param layer: Draw order among drawables; lower layers draw first.
                      Defaults to 0.
        :type layer: int
        :param is_static: Whether the drawable rarely changes. Defaults to False.
        :type is_static: bool
        """
        super().__init__()
        self.visible: bool = True
        self._transform: TransformComponent = transform
        self._layer: int = layer
        self._is_static: bool = is_static
        self._revision: int = 0

    @property
    def layer(self) -> int:
        """
        Get the draw order among drawables.

        :returns: The layer; lower layers draw first
        :rtype: int
        """
        return self._layer

    @property
    def is_static(self) -> bool:
        """
        Get whether the drawable rarely changes.

        :returns: True if an image of it can be kept between frames
        :rtype: bool
        """
        return self._is_static

    @property
    def appearance(self) -> tuple[Any, ...]:
        """
        Get a value that changes whenever the drawable would look different.

        The camera is not included.

        :returns: A value to compare with an earlier one
        :rtype: tuple[Any, ...]
        """
        return self.visible, self._revision, self._transform.local_to_world

    def get_clip_margin(self, world_to_screen: Affine2D) -> int:
        """
        Get how far inside the clip area drawing can be inexact.

        Override for drawables with lines, to return at least the length of
        the longest line plus its width.

        :param world_to_screen: The active camera's world-to-screen transform
        :type world_to_screen: Affine2D
        :returns: Distance from the edge of the clip area, in pixels. The
                  default is 0.
        :rtype: int
        """
        return 0

    @final
    def draw(self, surface: pygame.Surface, world_to_screen: Affine2D) -> None:
        """
        Draw this component onto a surface.

        Sealed. Called by the rendering System. Does nothing if not visible.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param world_to_screen: The active camera's world-to-screen transform
        :type world_to_screen: Affine2D
        """
        if not self.visible:
            return
        self._on_draw(surface, world_to_screen @ self._transform.local_to_world)

    @abstractmethod
    def _on_draw(self, surface: pygame.Surface, local_to_screen: Affine2D) -> None:
        """
        Draw local geometry onto a surface.

        :param surface: The surface to draw onto
        :type surface: pygame.Surface
        :param local_to_screen: Transform from the owner's local space to
                                screen pixels
        :type local_to_screen: Affine2D
        """
        ...

    def _mark_changed(self) -> None:
        """
        Record that the drawable looks different, so a kept image is replaced.
        """
        self._revision += 1

    def _on_set_up(self) -> None:
        """
        Register with the rendering System.
        """
        super()._on_set_up()
        # Imported here because the engine package imports components
        from beatclicker.engine import engine
        engine.event_dispatcher.publish("draw_register", drawable=self)

    def _on_tear_down(self) -> None:
        """
        Unregister from the rendering System.
        """
        from beatclicker.engine import engine
        engine.event_dispatcher.publish("draw_unregister", drawable=self)
        super()._on_tear_down()
