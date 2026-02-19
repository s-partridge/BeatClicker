"""
Base class for game entities within a GameMode.

GameElements are the tree-structured entities that live inside a GameMode —
managers, controllers, widgets, and any other objects with lifecycle and
behavior. Each element can own child elements; lifecycle cascades down the
tree. Capability flags (active, updatable, renderable) prune traversal.

Classes:
    GameElement: ABC for game entities with lifecycle, tree structure, and
                 capability flags
"""

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, final

from beatclicker.engine.component import Component

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Module-level counter for unique element IDs
_next_element_id = 0


def _allocate_element_id() -> int:
    """
    Allocate a unique element ID.

    :returns: The next available element ID
    :rtype: int
    """
    global _next_element_id
    element_id = _next_element_id
    _next_element_id += 1
    return element_id


class GameElement(ABC):
    """
    Abstract base class for game entities within a GameMode.

    GameElements form a tree: each element owns child elements. Lifecycle
    cascades down the tree — set_up() and tear_down() are called on all
    children automatically. Capability flags (active, updatable, renderable)
    control whether update() and render() traverse a subtree.

    Template Method Pattern
    =======================

    set_up() and tear_down() are sealed. Override the _on_* hooks instead.
    No super() calls are needed in hook implementations.

    Capability Flags
    ================

    :ivar active: When False, update() and render() skip this element and
                  its entire subtree.
    :vartype active: bool
    :ivar updatable: When False, _on_update() is not called on this element.
                     Children may still be updated if active is True.
    :vartype updatable: bool
    :ivar renderable: When False, _on_render() is not called on this element.
                      Children may still be rendered if active is True.
    :vartype renderable: bool

    Instance Variables
    ==================

    :ivar element_name: Human-readable name for this element (editable)
    :vartype element_name: str
    :ivar _element_id: Unique identifier assigned at creation
    :vartype _element_id: int
    :ivar _children: Child elements owned by this element
    :vartype _children: list[GameElement]
    :ivar _components: Components owned by this element
    :vartype _components: list[Component]
    """

    def __init__(
        self,
        name: str | None = None,
        active: bool = True,
        updatable: bool = True,
        renderable: bool = False
    ) -> None:
        """
        Initialize the game element.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :param active: Whether this element participates in update/render.
                       Defaults to True.
        :type active: bool
        :param updatable: Whether _on_update() is called on this element.
                          Defaults to True.
        :type updatable: bool
        :param renderable: Whether _on_render() is called on this element.
                           Defaults to False.
        :type renderable: bool
        """
        self._element_id: int = _allocate_element_id()
        self.element_name: str = name if name is not None else self.__class__.__name__
        self.active: bool = active
        self.updatable: bool = updatable
        self.renderable: bool = renderable
        self._children: list["GameElement"] = []
        self._components: list[Component] = []

    @property
    def element_id(self) -> int:
        """
        Unique identifier for this element (read-only).

        :returns: The element's unique ID
        :rtype: int
        """
        return self._element_id

    def add_child(self, element: "GameElement") -> None:
        """
        Add a child element to this element.

        The child is owned by this element. Its lifecycle will be managed
        by this element's set_up() and tear_down() calls.

        :param element: The child element to add
        :type element: GameElement
        """
        self._children.append(element)

    def add_component(self, component: Component) -> None:
        """
        Add a component to this element.

        The component's set_up() hook is called after adding.

        :param component: The component to add
        :type component: Component
        """
        self._components.append(component)
        component.set_up()

    @final
    def set_up(self) -> None:
        """
        Acquire resources and initialize this element and its subtree.

        Sealed. Override _on_set_up() to perform element-specific initialization.
        Calls _on_set_up(), then set_up() on all children.
        """
        self._on_set_up()
        for child in self._children:
            child.set_up()

    def _on_set_up(self) -> None:
        """
        Element-specific initialization hook.

        Override to acquire resources, subscribe to events, or initialize
        state that requires access to other elements or systems.
        """
        pass

    def update(self, dt: float) -> None:
        """
        Perform per-frame update logic.

        Skips this element and its subtree if active is False.
        Calls _on_update() if updatable, then recurses into children.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        if not self.active:
            return

        if self.updatable:
            self._on_update(dt)

        for child in self._children:
            child.update(dt)

    def _on_update(self, dt: float) -> None:
        """
        Element-specific update hook.

        Override to perform per-frame logic.

        :param dt: Time elapsed since last frame in seconds
        :type dt: float
        """
        pass

    def render(self, surface: object) -> None:
        """
        Render this element and its subtree.

        Skips this element and its subtree if active is False.
        Calls _on_render() if renderable, then recurses into children.

        :param surface: The surface to render to (typically pygame.Surface)
        :type surface: object
        """
        if not self.active:
            return

        if self.renderable:
            self._on_render(surface)

        for child in self._children:
            child.render(surface)

    def _on_render(self, surface: object) -> None:
        """
        Element-specific render hook.

        Override to draw this element to the surface.

        :param surface: The surface to render to
        :type surface: object
        """
        pass

    def handle_event(self, event: object) -> bool:
        """
        Process an input event.

        Skips this element and its subtree if active is False.
        Calls _on_handle_event(), then propagates to children until consumed.

        :param event: The event to handle
        :type event: object
        :returns: True if the event was consumed, False otherwise
        :rtype: bool
        """
        if not self.active:
            return False

        if self._on_handle_event(event):
            return True

        for child in self._children:
            if child.handle_event(event):
                return True

        return False

    def _on_handle_event(self, event: object) -> bool:
        """
        Element-specific event handling hook.

        Override to process input events. Return True to consume the event
        and stop propagation to children.

        :param event: The event to handle
        :type event: object
        :returns: True if consumed, False otherwise
        :rtype: bool
        """
        return False

    @final
    def tear_down(self) -> None:
        """
        Release resources before destruction.

        Sealed. Override _on_tear_down() for element-specific cleanup.
        Calls _on_tear_down(), tears down all children in reverse order,
        then tears down all components.
        """
        self._on_tear_down()

        for child in reversed(self._children):
            child.tear_down()
        self._children.clear()

        for component in self._components:
            component.tear_down()
        self._components.clear()

    def _on_tear_down(self) -> None:
        """
        Element-specific teardown hook.

        Override to release resources, unsubscribe from events, or save
        state before destruction. Children and components are torn down
        automatically after this hook returns.
        """
        pass

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}"
            f"(id={self._element_id}, name={self.element_name!r})"
        )
