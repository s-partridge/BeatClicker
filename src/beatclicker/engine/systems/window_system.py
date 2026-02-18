"""
PyGame window management system.

WindowSystem creates and owns the PyGame display surface. It handles
window-level events (ESC, resize) and flips the display each frame.
Widget rendering is driven by the active GameMode's element tree traversal.

Classes:
    WindowSystem: System managing PyGame window and display
"""

from typing import Any

import pygame

from beatclicker.engine.system import System


class WindowSystem(System):
    """
    System managing PyGame window and display.

    Creates and owns the PyGame display surface. Handles window-level
    events (ESC to quit, resize). Flips the display each frame after
    the active GameMode has rendered its element tree.

    Instance Variables
    ==================

    :ivar _width: Window width in pixels
    :vartype _width: int
    :ivar _height: Window height in pixels
    :vartype _height: int
    :ivar _title: Window title
    :vartype _title: str
    :ivar _surface: PyGame display surface
    :vartype _surface: pygame.Surface or None
    """

    def __init__(
        self, width: int, height: int, title: str, name: str | None = None
    ) -> None:
        """
        Initialize the window system.

        :param width: Window width in pixels
        :type width: int
        :param height: Window height in pixels
        :type height: int
        :param title: Window title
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

        :returns: The PyGame display surface
        :rtype: pygame.Surface
        :raises RuntimeError: If called before set_up()
        """
        if self._surface is None:
            raise RuntimeError("WindowSystem not initialized; call set_up() first")
        return self._surface

    @property
    def width(self) -> int:
        """
        Get the window width.

        :returns: Window width in pixels
        :rtype: int
        """
        return self._width

    @property
    def height(self) -> int:
        """
        Get the window height.

        :returns: Window height in pixels
        :rtype: int
        """
        return self._height

    def get_hooks(self) -> list[str]:
        """
        Return the hooks this system implements.

        :returns: List of hook names
        :rtype: list[str]
        """
        return ["set_up", "render", "handle_event", "tear_down"]

    def set_up(self) -> None:
        """
        Initialize PyGame display.

        Creates the display surface with the configured dimensions and title.
        """
        pygame.display.set_caption(self._title)
        self._surface = pygame.display.set_mode((self._width, self._height))

    def flip(self) -> None:
        """
        Flip the display buffer to show the current frame.
        """
        pygame.display.flip()

    def render(self) -> None:
        """
        Flip the display to present the current frame.

        Widget rendering is performed by the active GameMode's element tree
        traversal before this hook is called by the engine.
        """
        pygame.display.flip()

    def handle_event(self, event: Any) -> bool:
        """
        Handle window-level events.

        Handles ESC key to quit by posting a QUIT event.

        :param event: The PyGame event to handle
        :type event: pygame.event.Event
        :returns: True if the event was consumed
        :rtype: bool
        """
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return True
        return False

    def tear_down(self) -> None:
        """
        Clean up PyGame display.
        """
        self._surface = None
        pygame.display.quit()
