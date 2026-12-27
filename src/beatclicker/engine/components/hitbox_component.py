"""
Area of an entity that can be picked with the pointer.

Classes:
    HitboxComponent: Component that makes an entity pickable
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Sequence

from beatclicker.engine.component import Component
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.polygon import get_distance_to_polygon
from beatclicker.engine.math.vec2 import Vec2

if TYPE_CHECKING:
    from beatclicker.engine.entity import Entity


class HitboxComponent(Component):
    """
    Component that makes an entity pickable.

    A hitbox is not drawn, and is separate from the entity's drawables, so that
    how something looks can change without changing where it can be picked.

    On set up, it registers with the PickingSystem by publishing
    hitbox_register; on tear down, it publishes hitbox_unregister.

    Instance Variables
    ==================

    :ivar entity: What is picked
    :vartype entity: Entity
    :ivar layer: Which hitbox is picked where several are; higher layers first
    :vartype layer: int
    :ivar _transform: The entity's transform
    :vartype _transform: TransformComponent
    :ivar _corners: The hitbox's corners, in the entity's local space
    :vartype _corners: list[tuple[float, float]]
    """

    def __init__(self, entity: Entity, transform: TransformComponent, corners: Sequence[Vec2],
                 layer: int = 0) -> None:
        """
        Initialize the hitbox.

        :param entity: What is picked
        :type entity: Entity
        :param transform: The entity's transform
        :type transform: TransformComponent
        :param corners: The hitbox's corners, in the entity's local space
        :type corners: Sequence[Vec2]
        :param layer: Which hitbox is picked where several are; higher layers
                      first. Defaults to 0.
        :type layer: int
        :raises ValueError: If there are fewer than three corners
        """
        super().__init__()
        if len(corners) < 3:
            raise ValueError(f"A hitbox needs at least 3 corners, got {len(corners)}")
        self.entity: Entity = entity
        self.layer: int = layer
        self._transform: TransformComponent = transform
        self._corners: list[tuple[float, float]] = [corner.to_tuple() for corner in corners]

    def get_distance(self, world_point: Vec2) -> float:
        """
        Get the distance from a point to the hitbox.

        :param world_point: The point, in the world
        :type world_point: Vec2
        :returns: Distance in world units, or 0 if the point is inside
        :rtype: float
        """
        corners = self._transform.local_to_world.transform_points(self._corners)
        return get_distance_to_polygon(world_point, [Vec2(x, y) for x, y in corners])

    def get_distance_to_center(self, world_point: Vec2) -> float:
        """
        Get the distance from a point to the entity's position.

        :param world_point: The point, in the world
        :type world_point: Vec2
        :returns: Distance in world units
        :rtype: float
        """
        return self._transform.position.distance_to(world_point)

    def _on_set_up(self) -> None:
        """
        Register with the PickingSystem.
        """
        super()._on_set_up()
        # Imported here because the engine package imports components
        from beatclicker.engine import engine
        engine.event_dispatcher.publish("hitbox_register", hitbox=self)

    def _on_tear_down(self) -> None:
        """
        Unregister from the PickingSystem.
        """
        from beatclicker.engine import engine
        engine.event_dispatcher.publish("hitbox_unregister", hitbox=self)
        super()._on_tear_down()
