"""
Finding what is under the pointer.

Classes:
    PickingSystem: System that finds the entity at a point in the world
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from beatclicker.engine.components.listener import Listener
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.system import System

if TYPE_CHECKING:
    from beatclicker.engine.components.hitbox_component import HitboxComponent
    from beatclicker.engine.entity import Entity


class PickingSystem(System):
    """
    System that finds the entity at a point in the world.

    HitboxComponents register through hitbox_register and hitbox_unregister.
    PickingSystem keeps the list. It knows only about hitboxes; a game with a
    board looks for a hex itself when nothing is picked.

    Each pick checks every hitbox, which is fine for clicks and pointer
    movement with up to a few hundred of them.

    Instance Variables
    ==================

    :ivar _hitboxes: Registered hitboxes
    :vartype _hitboxes: list[HitboxComponent]
    :ivar _listener: Subscriptions to registration events, None before set_up()
    :vartype _listener: Listener or None
    """

    def __init__(self, name: str | None = None) -> None:
        """
        Initialize with no hitboxes.

        :param name: Human-readable name. Defaults to "PickingSystem".
        :type name: str or None
        """
        super().__init__(name)
        self._hitboxes: list[HitboxComponent] = []
        self._listener: Listener | None = None

    def pick(self, world_point: Vec2, margin: float = 0.0) -> Entity | None:
        """
        Find the entity at a point.

        Of several hitboxes in reach, the one on the highest layer is picked.
        Within a layer, it is the nearest one, or the one whose center is
        nearest if the point is inside several.

        :param world_point: The point, in the world
        :type world_point: Vec2
        :param margin: How far outside a hitbox still counts, in world units.
                       Defaults to 0.
        :type margin: float
        :returns: The entity, or None if there is none
        :rtype: Entity or None
        """
        picked = None
        picked_rank = None
        for hitbox in self._hitboxes:
            distance = hitbox.get_distance(world_point)
            if distance > margin:
                continue
            rank = (-hitbox.layer, distance, hitbox.get_distance_to_center(world_point))
            if picked_rank is None or rank < picked_rank:
                picked, picked_rank = hitbox.entity, rank
        return picked

    def _on_set_up(self) -> None:
        """
        Subscribe to registration events.
        """
        super()._on_set_up()
        from beatclicker.engine import engine
        self._listener = Listener(engine.event_dispatcher)
        self._listener.set_up()
        self._listener.subscribe("hitbox_register", self._on_hitbox_register)
        self._listener.subscribe("hitbox_unregister", self._on_hitbox_unregister)

    def _on_tear_down(self) -> None:
        """
        Unsubscribe and forget every hitbox.
        """
        if self._listener is not None:
            self._listener.tear_down()
            self._listener = None
        self._hitboxes.clear()
        super()._on_tear_down()

    def _on_hitbox_register(self, hitbox: HitboxComponent) -> None:
        """
        Add a hitbox.

        :param hitbox: The hitbox
        :type hitbox: HitboxComponent
        """
        self._hitboxes.append(hitbox)

    def _on_hitbox_unregister(self, hitbox: HitboxComponent) -> None:
        """
        Remove a hitbox.

        :param hitbox: The hitbox
        :type hitbox: HitboxComponent
        """
        if hitbox in self._hitboxes:
            self._hitboxes.remove(hitbox)
