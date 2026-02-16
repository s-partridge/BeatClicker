"""
PyGame window management system.

WindowSystem owns the PyGame display surface and handles window lifecycle.
Game creates a root widget and passes it via set_root(). WindowSystem
renders the widget tree and distributes events to it.

Classes:
    WindowSystem: System managing PyGame window and display
"""

from typing import Any

import pygame

from beatclicker.engine.system import System


class WindowSystem(System):
    """
    System managing PyGame window and display.

    Creates and owns the PyGame display surface. Game passes in a root
    widget via set_root(), and WindowSystem handles rendering the widget
    tree and distributing events.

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
    :ivar _root: Root widget of the UI tree
    :vartype _root: Widget or None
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
        self._root: Any = None  # Widget, but that's defined in Phase 2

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

    def get_hooks(self) -> list[str]:
        """
        Return the hooks this system implements.

        :returns: List of hook names
        :rtype: list[str]
        """
        return ["set_up", "update", "render", "handle_event", "tear_down"]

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

    def set_root(self, widget: Any) -> None:
        """
        Set the root widget of the UI tree.

        Game creates a root widget (game-specific layout) and passes it here.
        WindowSystem renders this tree and distributes events to it.

        :param widget: The root widget
        :type widget: Widget
        """
        self._root = widget

    def set_up(self) -> None:
        """
        Initialize PyGame display.

        Creates the display surface with the configured dimensions and title.
        """
        pygame.display.set_caption(self._title)
        self._surface = pygame.display.set_mode((self._width, self._height))

    def render(self) -> None:
        """
        Render the frame.

        Clears the screen, draws the widget tree in z-order (if set),
        and flips the display.
        """
        if self._surface is None:
            return

        # Clear screen
        self._surface.fill((0, 0, 0))

        # Draw widget tree if set
        if self._root is not None and hasattr(self._root, "draw"):
            self._root.draw(self._surface)

        # Flip display
        pygame.display.flip()

    def handle_event(self, event: Any) -> bool:
        """
        Distribute event to widget tree.

        Handles ESC key to quit by posting a QUIT event.
        Other events are passed to the widget tree.

        :param event: The PyGame event to handle
        :type event: pygame.event.Event
        :returns: True if the event was consumed
        :rtype: bool
        """
        # Handle ESC key to quit
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return True

        # Pass to widget tree
        if self._root is not None and hasattr(self._root, "handle_event"):
            return self._root.handle_event(event)
        return False

    def update(self, dt: float) -> None:
        """
        Update the widget tree.

        :param dt: Time elapsed since last frame in milliseconds
        :type dt: float
        """
        if self._root is not None and hasattr(self._root, "update"):
            self._root.update(dt)

    def tear_down(self) -> None:
        """
        Clean up PyGame display.
        """
        self._surface = None
        pygame.display.quit()
