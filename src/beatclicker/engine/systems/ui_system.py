"""
Giving the UI the first chance at input.

Classes:
    UISystem: System that passes input to WidgetContexts
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pygame

from beatclicker.engine.components.listener import Listener
from beatclicker.engine.system import System

if TYPE_CHECKING:
    from beatclicker.engine.widgets.widget_context import WidgetContext


class UISystem(System):
    """
    System that passes input to WidgetContexts, before anything else sees it.

    Must be registered before the InputSystem, since systems receive events in
    the order they are registered. Input that the UI uses goes no further.

    WidgetContexts are offered input from the topmost down, in the reverse of
    the order they are painted. Hidden ones are skipped.

    Pointer Input
    =============

    Whatever a mouse button is pressed on receives it until it is released,
    wherever the pointer goes. A press on a button that slides onto the game is
    never seen by the game, and a drag that begins in the game is not
    interrupted by passing over the UI.

    A press belongs to the UI if a widget uses it, or if the UI covers the
    pointer, such as with the background of a panel. The wheel belongs to
    whichever is under the pointer.

    Instance Variables
    ==================

    :ivar _contexts: Registered WidgetContexts, in paint order
    :vartype _contexts: list[WidgetContext]
    :ivar _listener: Subscriptions to registration events, None before set_up()
    :vartype _listener: Listener or None
    :ivar _ui_buttons: Mouse buttons that were pressed on the UI and are held
    :vartype _ui_buttons: set[int]
    :ivar _game_buttons: Mouse buttons that were pressed elsewhere and are held
    :vartype _game_buttons: set[int]
    :ivar _pointer: The last known pointer position, in screen pixels
    :vartype _pointer: tuple[int, int]
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize with no WidgetContexts.

        :param name: Human-readable name. Defaults to "UISystem".
        :type name: str or None
        """
        super().__init__(name)
        self._contexts: list[WidgetContext] = []
        self._listener: Listener | None = None
        self._ui_buttons: set[int] = set()
        self._game_buttons: set[int] = set()
        self._pointer: tuple[int, int] = (0, 0)

    def handle_event(self, event: Any) -> bool:
        """
        Offer an event to the UI.

        :param event: A pygame event
        :type event: pygame.event.Event
        :returns: True if it belongs to the UI, and should go no further
        :rtype: bool
        """
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            self._pointer = event.pos

        if event.type == pygame.MOUSEBUTTONDOWN:
            belongs_to_ui = self._offer_at_pointer(event)
            (self._ui_buttons if belongs_to_ui else self._game_buttons).add(event.button)
            return belongs_to_ui

        if event.type == pygame.MOUSEBUTTONUP:
            self._game_buttons.discard(event.button)
            if event.button not in self._ui_buttons:
                return False
            self._ui_buttons.remove(event.button)
            self._offer(event)
            return True

        if event.type == pygame.MOUSEMOTION:
            # Every context sees movement, so that whatever the pointer left can
            # stop showing that it is there
            for context in self._get_contexts_from_top():
                context.handle_ui_event(event)
            if self._game_buttons:
                return False
            return bool(self._ui_buttons) or any(
                context.covers_point(self._pointer) for context in self._get_contexts_from_top())

        if event.type == pygame.MOUSEWHEEL:
            return not self._game_buttons and self._offer_at_pointer(event)

        return self._offer(event)

    def _offer(self, event: Any) -> bool:
        """
        Offer an event to each visible context, from the top, until one uses it.

        :param event: A pygame event
        :type event: pygame.event.Event
        :returns: True if one of them used it
        :rtype: bool
        """
        return any(context.handle_ui_event(event) for context in self._get_contexts_from_top())

    def _offer_at_pointer(self, event: Any) -> bool:
        """
        Offer an event to each visible context, from the top, until one uses it
        or covers the pointer. What is behind a context that covers the pointer
        cannot be clicked, even if the context has no use for the click.

        :param event: A pygame event
        :type event: pygame.event.Event
        :returns: True if one of them used it or covers the pointer
        :rtype: bool
        """
        return any(context.handle_ui_event(event) or context.covers_point(self._pointer)
                   for context in self._get_contexts_from_top())

    def _get_contexts_from_top(self) -> list[WidgetContext]:
        """
        Get the contexts that are showing, topmost first.

        :returns: The contexts. A copy, because handling an event may add or
                  remove some.
        :rtype: list[WidgetContext]
        """
        return [context for context in reversed(self._contexts)
                if context.visible and context.active]

    def _on_set_up(self) -> None:
        """
        Subscribe to registration events.
        """
        super()._on_set_up()
        from beatclicker.engine import engine
        self._listener = Listener(engine.event_dispatcher)
        self._listener.set_up()
        self._listener.subscribe("paint_register", self._on_paint_register)
        self._listener.subscribe("paint_unregister", self._on_paint_unregister)
        self._listener.subscribe("paint_reorder", self._on_paint_reorder)

    def _on_tear_down(self) -> None:
        """
        Unsubscribe and forget every context and held button.
        """
        if self._listener is not None:
            self._listener.tear_down()
            self._listener = None
        self._contexts.clear()
        self._ui_buttons.clear()
        self._game_buttons.clear()
        super()._on_tear_down()

    def _on_paint_register(self, widget_context: WidgetContext, z_index: int) -> None:
        """
        Add a WidgetContext.

        :param widget_context: The context
        :type widget_context: WidgetContext
        :param z_index: The context's paint order
        :type z_index: int
        """
        self._contexts.append(widget_context)
        self._contexts.sort(key=_get_z_index)

    def _on_paint_unregister(self, widget_context: WidgetContext) -> None:
        """
        Remove a WidgetContext.

        :param widget_context: The context
        :type widget_context: WidgetContext
        """
        if widget_context in self._contexts:
            self._contexts.remove(widget_context)

    def _on_paint_reorder(self, widget_context: WidgetContext, z_index: int) -> None:
        """
        Change a WidgetContext's paint order.

        :param widget_context: The context
        :type widget_context: WidgetContext
        :param z_index: The new paint order
        :type z_index: int
        """
        widget_context.z_index = z_index
        self._contexts.sort(key=_get_z_index)


def _get_z_index(widget_context: WidgetContext) -> int:
    """
    Get a WidgetContext's z_index, for sorting.

    :param widget_context: The context
    :type widget_context: WidgetContext
    :returns: The context's z_index
    :rtype: int
    """
    return widget_context.z_index
