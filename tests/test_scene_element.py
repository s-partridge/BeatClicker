"""Tests for TransformComponent and SceneElement."""

import math

import pytest

from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Affine2D, Vec2
from beatclicker.engine.object_state import ObjectState
from beatclicker.engine.scene_element import SceneElement


class CountingTransform(TransformComponent):
    """Transform that counts how many times its matrices are rebuilt."""

    def __init__(self) -> None:
        super().__init__()
        self.rebuild_count = 0

    def _rebuild_transform(self) -> None:
        super()._rebuild_transform()
        self.rebuild_count += 1


def assert_points_close(actual: Vec2, expected: Vec2) -> None:
    """Assert that two points are approximately equal."""
    assert actual.to_tuple() == pytest.approx(expected.to_tuple())


# --- TransformComponent ---

class TestTransformComponent:
    def test_defaults_to_identity(self) -> None:
        transform = TransformComponent()
        assert transform.position == Vec2()
        assert transform.rotation == 0.0
        assert transform.scale == Vec2(1.0, 1.0)
        assert transform.local_to_world == Affine2D.identity()

    def test_constructor_values(self) -> None:
        transform = TransformComponent(Vec2(3.0, 4.0), math.pi, Vec2(2.0, 2.0))
        assert transform.position == Vec2(3.0, 4.0)
        assert transform.rotation == math.pi
        assert transform.scale == Vec2(2.0, 2.0)

    def test_local_to_world_scales_rotates_then_translates(self) -> None:
        transform = TransformComponent(Vec2(10.0, 0.0), math.pi / 2.0, Vec2(2.0, 1.0))
        # (1, 0) scales to (2, 0), rotates to (0, 2), translates to (10, 2)
        assert_points_close(transform.local_to_world.transform_point(Vec2(1.0, 0.0)),
                            Vec2(10.0, 2.0))

    def test_changing_a_value_updates_the_matrix(self) -> None:
        transform = TransformComponent()
        assert transform.local_to_world.transform_point(Vec2()) == Vec2()

        transform.position = Vec2(5.0, 6.0)
        assert transform.local_to_world.transform_point(Vec2()) == Vec2(5.0, 6.0)

        transform.scale = Vec2(3.0, 3.0)
        assert transform.local_to_world.transform_point(Vec2(1.0, 0.0)) == Vec2(8.0, 6.0)

        transform.rotation = math.pi
        assert_points_close(transform.local_to_world.transform_point(Vec2(1.0, 0.0)),
                            Vec2(2.0, 6.0))

    def test_matrix_is_current_without_update(self) -> None:
        """The matrix is rebuilt on read, not during update()."""
        transform = TransformComponent()
        transform.position = Vec2(1.0, 2.0)
        assert transform.local_to_world.tx == 1.0
        assert transform.local_to_world.ty == 2.0

    def test_rebuilds_once_per_change(self) -> None:
        transform = CountingTransform()
        transform.local_to_world
        transform.local_to_world
        assert transform.rebuild_count == 1

        transform.position = Vec2(1.0, 0.0)
        transform.rotation = 0.5
        assert transform.rebuild_count == 1

        transform.local_to_world
        transform.local_to_world
        assert transform.rebuild_count == 2


# --- SceneElement ---

class TestSceneElement:
    def test_creates_default_transform(self) -> None:
        element = SceneElement()
        assert type(element.root_transform) is TransformComponent

    def test_takes_ownership_of_supplied_transform(self) -> None:
        transform = CountingTransform()
        element = SceneElement(transform=transform)
        assert element.root_transform is transform

    def test_transform_is_set_up_with_element(self) -> None:
        element = SceneElement()
        assert element.root_transform.state is ObjectState.CREATED

        element.set_up()
        assert element.root_transform.state is ObjectState.READY

    def test_transform_is_torn_down_with_element(self) -> None:
        element = SceneElement()
        element.set_up()
        transform = element.root_transform

        element.tear_down()
        assert transform.state is ObjectState.DESTROYED

    def test_constructor_passes_flags_and_name(self) -> None:
        element = SceneElement(name="Piece", active=False, updatable=False)
        assert element.element_name == "Piece"
        assert element.active is False
        assert element.updatable is False
