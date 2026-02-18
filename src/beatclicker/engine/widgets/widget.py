"""
Base class for UI elements in the widget hierarchy.

Widgets are visual UI elements that can handle events, update state, and render
to a surface. They extend GameElement, inheriting the full tree structure,
component lifecycle, and capability flags. Widgets have renderable=True and
updatable=True by default.

Classes:
    Widget: ABC for all UI elements
"""

from abc import abstractmethod
from typing import Any

import pygame

from beatclicker.engine.game_element import GameElement


# Z-index constants for widget layering
Z_BACKGROUND = 0
Z_CONTENT = 10
Z_OVERLAY = 20
Z_PANEL = 30
Z_MENU = 40
Z_DROPDOWN = 50
Z_MODAL = 100


class Widget(GameElement):
    """
    Abstract base class for UI elements.

    Widgets are visual GameElements — they render to a surface, process
    input events, and participate in the full GameElement tree lifecycle.
    renderable=True and updatable=True are set by default.

    Rendering is split into two responsibilities:
    - draw(): renders this widget's own visual content (background, text, etc.)
    - _on_render() calls draw() for this widget; GameElement traversal handles children

    Each subclass implements draw() to render its own content. Children
    (if any) are rendered by the GameElement tree traversal automatically —
    override draw() without drawing children.

    Instance Variables
    ==================

    :ivar z_index: Render order within the paint list (higher = on top)
    :vartype z_index: int
    :ivar visible: When False, draw() is skipped during render
    :vartype visible: bool
    :ivar enabled: When False, event handling is skipped
    :vartype enabled: bool
    """

    def __init__(
        self,
        z_index: int = Z_CONTENT,
        name: str | None = None
    ) -> None:
        """
        Initialize the widget.

        :param z_index: Render order (higher = on top). Defaults to Z_CONTENT.
        :type z_index: int
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        super().__init__(name=name, active=True, updatable=True, renderable=True)
        self.z_index: int = z_index
        self.visible: bool = True
        self.enabled: bool = True

    def render(self, surface: Any) -> None:
        """
        Render this widget to the surface.

        Calls _on_render() which delegates to draw(). Does NOT recurse into
        children via the GameElement traversal — child rendering is handled
        by draw() on Container subclasses. This separates Widget's draw()
        chain from the GameElement update/lifecycle traversal.

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        if not self.active:
            return
        self._on_render(surface)

    def _on_render(self, surface: Any) -> None:
        """
        Render this widget's visual content to the surface.

        Calls draw() if the widget is visible.

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        if self.visible:
            self.draw(surface)

    @abstractmethod
    def draw(self, surface: pygame.Surface) -> None:
        """
        Render this widget and its children to a surface.

        Implement to draw this widget's visual content. Container subclasses
        should also call draw() on their children to propagate rendering.

        :param surface: The PyGame surface to render to
        :type surface: pygame.Surface
        """
        ...

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}"
            f"(id={self._element_id}, z={self.z_index})"
        )
