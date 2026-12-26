"""
PyGame window management system.

WindowSystem creates and owns the PyGame window and its display surface, and
presents finished frames. It does no drawing; the RenderSystem draws each
frame onto the surface and calls flip() when the frame is complete.

Classes:
    WindowSystem: System managing the PyGame window and display
"""

from __future__ import annotations

import pygame

from beatclicker.engine.system import System


class WindowSystem(System):
    """
    System managing the PyGame window and display.

    Creates the window on set_up and closes it on tear_down. Handles no input;
    keys such as ESC are bound to actions through the InputSystem.

    Instance Variables
    ==================

    :ivar _width: Window width in pixels.
    :vartype _width: int
    :ivar _height: Window height in pixels.
    :vartype _height: int
    :ivar _title: Window title string.
    :vartype _title: str
    :ivar _surface: PyGame display surface, None before set_up().
    :vartype _surface: pygame.Surface or None
    """

    def __init__(
        self, width: int, height: int, title: str, name: str | None = None
    ) -> None:
        """
        Initialize the window system.

        :param width: Window width in pixels.
        :type width: int
        :param height: Window height in pixels.
        :type height: int
        :param title: Window title.
        :type title: str
        :param name: Human-readable name. Defaults to "WindowSystem".
        :type name: str or None
        """
        super().__init__(name)
        self._width: int = width
        self._height: int = height
        self._title: str = title
        self._surface: pygame.Surface | None = None

    @property
    def surface(self) -> pygame.Surface:
        """
        Get the display surface.

        :returns: The PyGame display surface.
        :rtype: pygame.Surface
        :raises RuntimeError: If called before set_up().
        """
        if self._surface is None:
            raise RuntimeError("WindowSystem not initialized; call set_up() first")
        return self._surface

    @property
    def width(self) -> int:
        """
        Get the window width.

        :returns: Window width in pixels.
        :rtype: int
        """
        return self._width

    @property
    def height(self) -> int:
        """
        Get the window height.

        :returns: Window height in pixels.
        :rtype: int
        """
        return self._height

    def flip(self) -> None:
        """
        Present the finished frame.
        """
        pygame.display.flip()

    def _on_set_up(self) -> None:
        """
        Create the window.
        """
        super()._on_set_up()
        pygame.display.set_caption(self._title)
        self._surface = pygame.display.set_mode((self._width, self._height))

    def _on_tear_down(self) -> None:
        """
        Close the window.
        """
        self._surface = None
        pygame.display.quit()
        super()._on_tear_down()
