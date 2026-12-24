"""
Base class for anything drawn in the world.

Classes:
    DrawComponent: Component that draws its owner in world units
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, final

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
    on tear down, it publishes draw_unregister. The rendering System calls
    draw() once per frame for each registered, visible drawable, in layer
    order, lowest first.

    Subclasses implement _on_draw(). They describe geometry in the owner's
    local space, in world units, and pass it through the supplied
    local-to-screen transform to get pixels.

    Instance Variables
    ==================

    :ivar visible: When False, draw() does nothing
    :vartype visible: bool
    :ivar _transform: The owner's transform
    :vartype _transform: TransformComponent
    :ivar _layer: Draw order among drawables; lower layers draw first
    :vartype _layer: int
    """

    def __init__(self, transform: TransformComponent, layer: int = 0) -> None:
        """
        Initialize the drawable.

        :param transform: The owner's transform, which places local geometry
                          in the world
        :type transform: TransformComponent
        :param layer: Draw order among drawables; lower layers draw first.
                      Defaults to 0.
        :type layer: int
        """
        super().__init__()
        self.visible: bool = True
        self._transform: TransformComponent = transform
        self._layer: int = layer

    @property
    def layer(self) -> int:
        """
        Get the draw order among drawables.

        :returns: The layer; lower layers draw first
        :rtype: int
        """
        return self._layer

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
