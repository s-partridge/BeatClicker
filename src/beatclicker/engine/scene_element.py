"""
GameElement with a position in 2D world space.

Classes:
    SceneElement: GameElement that owns a root TransformComponent
"""

from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.game_element import GameElement


class SceneElement(GameElement):
    """
    GameElement that owns a root TransformComponent.

    A SceneElement has a place in the world. By default it creates a plain
    TransformComponent. Subclasses that need a derived transform, such as a
    camera, pass one to the constructor, and the element takes ownership of it.

    Instance Variables
    ==================

    :ivar _root_transform: The element's transform (read-only via property)
    :vartype _root_transform: TransformComponent
    """

    def __init__(
        self,
        name: str | None = None,
        active: bool = True,
        updatable: bool = True,
        transform: TransformComponent | None = None,
    ) -> None:
        """
        Initialize the scene element.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :param active: Whether this element participates in update traversal.
                       Defaults to True.
        :type active: bool
        :param updatable: Whether this element's components and _on_update()
                          are updated. Defaults to True.
        :type updatable: bool
        :param transform: Transform for this element to take ownership of. If
                          None, a default TransformComponent is created.
                          Defaults to None.
        :type transform: TransformComponent or None
        """
        super().__init__(name=name, active=active, updatable=updatable)
        if transform is None:
            transform = TransformComponent()
        self._root_transform: TransformComponent = transform
        self.add_component(transform)

    @property
    def root_transform(self) -> TransformComponent:
        """
        Get the element's transform.

        :returns: The root transform
        :rtype: TransformComponent
        """
        return self._root_transform
