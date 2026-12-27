"""Tests for polygon distances, HitboxComponent, and PickingSystem."""

import math
from typing import Iterator

import pytest

from beatclicker.engine.components.hitbox_component import HitboxComponent
from beatclicker.engine.math import Vec2
from beatclicker.engine.math.polygon import get_distance_to_polygon
from beatclicker.engine.scene_entity import SceneEntity
from beatclicker.engine.systems.picking_system import PickingSystem

# A square from (-1, -1) to (1, 1)
SQUARE = [Vec2(-1.0, -1.0), Vec2(1.0, -1.0), Vec2(1.0, 1.0), Vec2(-1.0, 1.0)]

# An arrowhead pointing up, with a dent in its base up to (0, 0)
ARROWHEAD = [Vec2(0.0, 2.0), Vec2(1.0, -1.0), Vec2(0.0, 0.0), Vec2(-1.0, -1.0)]


class Target(SceneEntity):
    """An entity with a square hitbox."""

    def __init__(self, x: float, y: float = 0.0, layer: int = 0) -> None:
        super().__init__()
        self.root_transform.position = Vec2(x, y)
        self.add_component(HitboxComponent(self, self.root_transform, SQUARE, layer))


@pytest.fixture
def picking() -> Iterator[PickingSystem]:
    system = PickingSystem()
    system.set_up()
    yield system
    system.tear_down()


# --- Distance to a polygon ---

@pytest.mark.parametrize("point, distance", [
    (Vec2(0.0, 0.0), 0.0),
    (Vec2(0.9, -0.9), 0.0),
    (Vec2(3.0, 0.5), 2.0),
    (Vec2(0.0, -1.5), 0.5),
    (Vec2(4.0, 5.0), 5.0),
])
def test_distance_to_a_square(point: Vec2, distance: float) -> None:
    """The last point is 3 right of and 4 above the nearest corner."""
    assert get_distance_to_polygon(point, SQUARE) == pytest.approx(distance)
    assert get_distance_to_polygon(point, SQUARE[::-1]) == pytest.approx(distance)


def test_dent_is_outside_the_polygon() -> None:
    """(0, -0.5) is in the dent, whose sides slope at 45 degrees."""
    assert get_distance_to_polygon(Vec2(0.0, 0.5), ARROWHEAD) == 0.0
    assert get_distance_to_polygon(Vec2(0.0, -0.5), ARROWHEAD) == pytest.approx(math.sqrt(0.125))


# --- Picking ---

def test_picks_what_is_under_the_point(picking: PickingSystem) -> None:
    target = Target(5.0)
    target.set_up()
    assert picking.pick(Vec2(5.5, 0.5)) is target
    assert picking.pick(Vec2(3.5, 0.0)) is None


def test_margin_reaches_outside_the_hitbox(picking: PickingSystem) -> None:
    target = Target(0.0)
    target.set_up()
    assert picking.pick(Vec2(1.3, 0.0), margin=0.2) is None
    assert picking.pick(Vec2(1.3, 0.0), margin=0.4) is target


def test_margin_is_in_world_units_whatever_the_scale(picking: PickingSystem) -> None:
    """At a tenth of the size, the hitbox ends at 0.1."""
    target = Target(0.0)
    target.root_transform.scale = Vec2(0.1, 0.1)
    target.set_up()
    assert picking.pick(Vec2(0.4, 0.0), margin=0.31) is target
    assert picking.pick(Vec2(0.4, 0.0), margin=0.29) is None


def test_nearest_is_picked_where_margins_overlap(picking: PickingSystem) -> None:
    left, right = Target(0.0), Target(3.0)
    left.set_up()
    right.set_up()
    assert picking.pick(Vec2(1.4, 0.0), margin=1.0) is left
    assert picking.pick(Vec2(1.6, 0.0), margin=1.0) is right


def test_nearest_center_is_picked_where_hitboxes_overlap(picking: PickingSystem) -> None:
    left, right = Target(0.0), Target(1.0)
    left.set_up()
    right.set_up()
    assert picking.pick(Vec2(0.4, 0.0)) is left
    assert picking.pick(Vec2(0.6, 0.0)) is right


def test_higher_layer_is_picked_first(picking: PickingSystem) -> None:
    building, ship = Target(0.0), Target(1.0, layer=1)
    building.set_up()
    ship.set_up()
    assert picking.pick(Vec2(0.1, 0.0)) is ship


def test_torn_down_entity_is_not_picked(picking: PickingSystem) -> None:
    target = Target(0.0)
    target.set_up()
    target.tear_down()
    assert picking.pick(Vec2(0.0, 0.0)) is None


def test_hitbox_needs_three_corners() -> None:
    entity = SceneEntity()
    with pytest.raises(ValueError):
        HitboxComponent(entity, entity.root_transform, SQUARE[:2])
