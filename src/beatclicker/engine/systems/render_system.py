"""
Rendering system that draws each frame.

RenderSystem owns everything that is drawn. Each frame it clears the window's
surface, draws registered drawables through the camera, draws registered
WidgetContexts on top in screen space, and asks the WindowSystem to present
the finished frame. Pass order is fixed in render() and does not depend on
system registration order.

Classes:
    RenderSystem: System that draws the scene and UI each frame
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from beatclicker.engine.camera_entity import CameraEntity
from beatclicker.engine.components.listener import Listener
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.system import System

if TYPE_CHECKING:
    from beatclicker.engine.components.draw_component import DrawComponent
    from beatclicker.engine.systems.window_system import WindowSystem
    from beatclicker.engine.widgets.widget_context import WidgetContext


class RenderSystem(System):
    """
    System that draws the scene and UI each frame.

    Drawables register through draw_register and draw_unregister.
    WidgetContexts register through paint_register, paint_unregister, and
    paint_reorder. RenderSystem keeps both registries.

    It owns a default camera, whose viewport matches the window. Must be
    registered after the WindowSystem it draws into, since it reads the
    window's surface.

    The Frame
    =========

    1. Clear the surface to the background color.
    2. Scene pass: visible drawables in layer order, through the camera.
    3. UI pass: visible WidgetContexts in z-order, in screen space.
    4. Present: the WindowSystem shows the finished frame.

    Instance Variables
    ==================

    :ivar background_color: Color the surface is cleared to each frame
    :vartype background_color: tuple[int, int, int]
    :ivar _window: The window to draw into and present
    :vartype _window: WindowSystem
    :ivar _camera: The default camera, None before set_up()
    :vartype _camera: CameraEntity or None
    :ivar _listener: Subscriptions to registration events, None before set_up()
    :vartype _listener: Listener or None
    :ivar _drawables: Registered drawables, sorted by layer
    :vartype _drawables: list[DrawComponent]
    :ivar _paint_list: Registered WidgetContexts, sorted by z_index
    :vartype _paint_list: list[WidgetContext]
    """

    def __init__(self, window: WindowSystem,
                 background_color: tuple[int, int, int] = (0, 0, 0),
                 name: str | None = None) -> None:
        """
        Initialize the rendering system.

        :param window: The window to draw into and present
        :type window: WindowSystem
        :param background_color: Color the surface is cleared to each frame.
                                 Defaults to black.
        :type background_color: tuple[int, int, int]
        :param name: Human-readable name. Defaults to "RenderSystem".
        :type name: str or None
        """
        super().__init__(name)
        self.background_color: tuple[int, int, int] = background_color
        self._window: WindowSystem = window
        self._camera: CameraEntity | None = None
        self._listener: Listener | None = None
        self._drawables: list[DrawComponent] = []
        self._paint_list: list[WidgetContext] = []

    @property
    def camera(self) -> CameraEntity:
        """
        Get the default camera.

        :returns: The camera the scene is drawn through
        :rtype: CameraEntity
        :raises RuntimeError: If called before set_up()
        """
        if self._camera is None:
            raise RuntimeError("RenderSystem not initialized; call set_up() first")
        return self._camera

    def render(self) -> None:
        """
        Draw and present one frame.
        """
        surface = self._window.surface
        surface.fill(self.background_color)

        world_to_screen = self.camera.camera_component.world_to_screen
        for drawable in self._drawables:
            drawable.draw(surface, world_to_screen)

        for widget_context in self._paint_list:
            widget_context.paint_context(surface)

        self._window.flip()

    def _on_set_up(self) -> None:
        """
        Create the default camera and subscribe to registration events.
        """
        super()._on_set_up()
        from beatclicker.engine import engine

        self._camera = CameraEntity(name="DefaultCamera")
        self._camera.camera_component.viewport_size = Vec2(float(self._window.width),
                                                           float(self._window.height))
        self._camera.set_up()

        self._listener = Listener(engine.event_dispatcher)
        self._listener.set_up()
        self._listener.subscribe("draw_register", self._on_draw_register)
        self._listener.subscribe("draw_unregister", self._on_draw_unregister)
        self._listener.subscribe("paint_register", self._on_paint_register)
        self._listener.subscribe("paint_unregister", self._on_paint_unregister)
        self._listener.subscribe("paint_reorder", self._on_paint_reorder)

    def _on_tear_down(self) -> None:
        """
        Unsubscribe, tear down the camera, and clear both registries.
        """
        if self._listener is not None:
            self._listener.tear_down()
            self._listener = None
        if self._camera is not None:
            self._camera.tear_down()
            self._camera = None
        self._drawables.clear()
        self._paint_list.clear()
        super()._on_tear_down()

    def _on_draw_register(self, drawable: DrawComponent) -> None:
        """
        Add a drawable to the scene pass.

        :param drawable: The drawable to add
        :type drawable: DrawComponent
        """
        self._drawables.append(drawable)
        # Sorting is stable, so drawables on the same layer keep registration order
        self._drawables.sort(key=_get_layer)

    def _on_draw_unregister(self, drawable: DrawComponent) -> None:
        """
        Remove a drawable from the scene pass.

        :param drawable: The drawable to remove
        :type drawable: DrawComponent
        """
        if drawable in self._drawables:
            self._drawables.remove(drawable)

    def _on_paint_register(self, widget_context: WidgetContext, z_index: int) -> None:
        """
        Add a WidgetContext to the UI pass.

        :param widget_context: The context to add
        :type widget_context: WidgetContext
        :param z_index: The context's paint order
        :type z_index: int
        """
        self._paint_list.append(widget_context)
        self._paint_list.sort(key=_get_z_index)

    def _on_paint_unregister(self, widget_context: WidgetContext) -> None:
        """
        Remove a WidgetContext from the UI pass.

        :param widget_context: The context to remove
        :type widget_context: WidgetContext
        """
        if widget_context in self._paint_list:
            self._paint_list.remove(widget_context)

    def _on_paint_reorder(self, widget_context: WidgetContext, z_index: int) -> None:
        """
        Change a WidgetContext's paint order.

        :param widget_context: The context to reorder
        :type widget_context: WidgetContext
        :param z_index: The new paint order
        :type z_index: int
        """
        widget_context.z_index = z_index
        self._paint_list.sort(key=_get_z_index)


def _get_layer(drawable: DrawComponent) -> int:
    """
    Get a drawable's layer, for sorting.

    :param drawable: The drawable
    :type drawable: DrawComponent
    :returns: The drawable's layer
    :rtype: int
    """
    return drawable.layer


def _get_z_index(widget_context: WidgetContext) -> int:
    """
    Get a WidgetContext's z_index, for sorting.

    :param widget_context: The context
    :type widget_context: WidgetContext
    :returns: The context's z_index
    :rtype: int
    """
    return widget_context.z_index
