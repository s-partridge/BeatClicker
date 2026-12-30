"""Tests for Component lifecycle and how Entity drives it."""

from beatclicker.engine.component import Component
from beatclicker.engine.components.broadcaster import Broadcaster
from beatclicker.engine.components.listener import Listener
from beatclicker.engine.entity import Entity
from beatclicker.engine.object_state import ObjectState
from beatclicker.engine.systems.event_dispatcher import EventDispatcher

DT = 0.25


class RecordingComponent(Component):
    """Component that appends each lifecycle hook it receives to a shared log."""

    def __init__(self, label: str, log: list[str]) -> None:
        super().__init__()
        self.label = label
        self.log = log
        self.set_up_count = 0
        self.updates: list[float] = []

    def _on_set_up(self) -> None:
        self.set_up_count += 1
        self.log.append(f"{self.label}.set_up")

    def update(self, dt: float) -> None:
        self.updates.append(dt)
        self.log.append(f"{self.label}.update")

    def _on_tear_down(self) -> None:
        self.log.append(f"{self.label}.tear_down")


class RecordingEntity(Entity):
    """Entity that appends each lifecycle hook it receives to a shared log."""

    def __init__(self, label: str, log: list[str], **kwargs) -> None:
        super().__init__(**kwargs)
        self.label = label
        self.log = log

    def _on_set_up(self) -> None:
        self.log.append(f"{self.label}.set_up")

    def _on_update(self, dt: float) -> None:
        self.log.append(f"{self.label}.update")

    def _on_tear_down(self) -> None:
        self.log.append(f"{self.label}.tear_down")


class SelfComposingEntity(RecordingEntity):
    """
    Entity that adds a component from _on_set_up(), as BeatClicker's
    entities do with Broadcaster and Listener.
    """

    def __init__(self, label: str, log: list[str]) -> None:
        super().__init__(label, log)
        self.late_component = RecordingComponent("late", log)
        self.state_when_added: ObjectState | None = None

    def _on_set_up(self) -> None:
        super()._on_set_up()
        self.add_component(self.late_component)
        self.state_when_added = self.late_component.state


class PingRecorder:
    """Records the value of each ping event it receives."""

    def __init__(self) -> None:
        self.received: list[int] = []

    def on_ping(self, value: int) -> None:
        self.received.append(value)


class ListeningEntity(Entity):
    """Entity that subscribes through a Listener created in _on_set_up()."""

    def __init__(self, dispatcher: EventDispatcher) -> None:
        super().__init__()
        self.dispatcher = dispatcher
        self.received: list[int] = []

    def _on_set_up(self) -> None:
        listener = Listener(self.dispatcher)
        self.add_component(listener)
        listener.subscribe("ping", self.on_ping)

    def on_ping(self, value: int) -> None:
        self.received.append(value)


# --- Component ---

class TestComponent:
    def test_starts_created(self) -> None:
        assert Component().state is ObjectState.CREATED

    def test_set_up_marks_ready_and_calls_hook(self) -> None:
        log: list[str] = []
        component = RecordingComponent("c", log)
        component.set_up()
        assert component.state is ObjectState.READY
        assert log == ["c.set_up"]

    def test_tear_down_marks_destroyed_and_calls_hook(self) -> None:
        log: list[str] = []
        component = RecordingComponent("c", log)
        component.set_up()
        component.tear_down()
        assert component.state is ObjectState.DESTROYED
        assert log == ["c.set_up", "c.tear_down"]

    def test_default_update_does_nothing(self) -> None:
        component = Component()
        component.update(DT)
        assert component.state is ObjectState.CREATED

    def test_engine_components_initialize_state(self) -> None:
        dispatcher = EventDispatcher()
        assert Broadcaster(dispatcher).state is ObjectState.CREATED
        assert Listener(dispatcher).state is ObjectState.CREATED


# --- Listener and Broadcaster ---

class TestEngineComponents:
    def test_listener_unsubscribes_on_tear_down(self) -> None:
        dispatcher = EventDispatcher()
        recorder = PingRecorder()
        listener = Listener(dispatcher)
        listener.set_up()
        listener.subscribe("ping", recorder.on_ping)

        dispatcher.publish("ping", value=1)
        listener.tear_down()
        dispatcher.publish("ping", value=2)

        assert recorder.received == [1]
        assert listener.state is ObjectState.DESTROYED

    def test_listener_in_entity_stops_receiving_after_tear_down(self) -> None:
        dispatcher = EventDispatcher()
        entity = ListeningEntity(dispatcher)
        entity.set_up()

        broadcaster = Broadcaster(dispatcher)
        broadcaster.publish("ping", value=1)
        entity.tear_down()
        broadcaster.publish("ping", value=2)

        assert entity.received == [1]


# --- Entity lifecycle state ---

class TestEntityState:
    def test_state_progression(self) -> None:
        entity = RecordingEntity("e", [])
        assert entity.state is ObjectState.CREATED
        entity.set_up()
        assert entity.state is ObjectState.READY
        entity.tear_down()
        assert entity.state is ObjectState.DESTROYED


# --- Set up ---

class TestEntitySetUp:
    def test_component_added_before_set_up_waits_for_entity(self) -> None:
        log: list[str] = []
        entity = RecordingEntity("e", log)
        component = RecordingComponent("c", log)
        entity.add_component(component)

        assert component.state is ObjectState.CREATED
        assert log == []

        entity.set_up()
        assert component.state is ObjectState.READY

    def test_components_set_up_in_order_before_entity_hook(self) -> None:
        log: list[str] = []
        entity = RecordingEntity("e", log)
        entity.add_component(RecordingComponent("first", log))
        entity.add_component(RecordingComponent("second", log))

        entity.set_up()

        assert log == ["first.set_up", "second.set_up", "e.set_up"]

    def test_component_added_during_set_up_is_set_up_immediately(self) -> None:
        log: list[str] = []
        entity = SelfComposingEntity("e", log)

        entity.set_up()

        assert entity.state_when_added is ObjectState.READY
        assert entity.late_component.set_up_count == 1
        assert log == ["e.set_up", "late.set_up"]

    def test_component_added_after_set_up_is_set_up_immediately(self) -> None:
        log: list[str] = []
        entity = RecordingEntity("e", log)
        entity.set_up()

        component = RecordingComponent("c", log)
        entity.add_component(component)

        assert component.state is ObjectState.READY
        assert component.set_up_count == 1

    def test_children_set_up_after_parent_components_and_hook(self) -> None:
        log: list[str] = []
        parent = RecordingEntity("parent", log)
        child = RecordingEntity("child", log)
        parent.add_component(RecordingComponent("parent_component", log))
        child.add_component(RecordingComponent("child_component", log))
        parent.add_child(child)

        parent.set_up()

        assert log == [
            "parent_component.set_up",
            "parent.set_up",
            "child_component.set_up",
            "child.set_up",
        ]


# --- Update ---

class TestEntityAddChild:
    def test_child_added_after_set_up_is_set_up_and_torn_down_once(self) -> None:
        log: list[str] = []
        parent = RecordingEntity("parent", log)
        parent.set_up()
        child = RecordingEntity("child", log)
        parent.add_child(child)
        assert child.state is ObjectState.READY
        parent.tear_down()
        assert child.state is ObjectState.DESTROYED
        assert log == ["parent.set_up", "child.set_up", "parent.tear_down", "child.tear_down"]

    def test_child_added_while_setting_up_is_set_up_once(self) -> None:
        log: list[str] = []
        child = RecordingEntity("child", log)

        class SelfPopulatingEntity(RecordingEntity):
            """Entity that adds a child from _on_set_up()."""

            def _on_set_up(self) -> None:
                super()._on_set_up()
                self.add_child(child)

        SelfPopulatingEntity("parent", log).set_up()
        assert log == ["parent.set_up", "child.set_up"]


class TestEntityUpdate:
    def test_components_update_before_entity_hook(self) -> None:
        log: list[str] = []
        entity = RecordingEntity("e", log)
        component = RecordingComponent("c", log)
        entity.add_component(component)
        entity.set_up()
        log.clear()

        entity.update(DT)

        assert log == ["c.update", "e.update"]
        assert component.updates == [DT]

    def test_not_updatable_skips_components_but_updates_children(self) -> None:
        log: list[str] = []
        parent = RecordingEntity("parent", log, updatable=False)
        parent.add_component(RecordingComponent("parent_component", log))
        child = RecordingEntity("child", log)
        child.add_component(RecordingComponent("child_component", log))
        parent.add_child(child)
        parent.set_up()
        log.clear()

        parent.update(DT)

        assert log == ["child_component.update", "child.update"]

    def test_inactive_skips_components_and_subtree(self) -> None:
        log: list[str] = []
        parent = RecordingEntity("parent", log, active=False)
        parent.add_component(RecordingComponent("parent_component", log))
        parent.add_child(RecordingEntity("child", log))
        parent.set_up()
        log.clear()

        parent.update(DT)

        assert log == []


# --- Tear down ---

class TestEntityTearDown:
    def test_tear_down_order(self) -> None:
        log: list[str] = []
        parent = RecordingEntity("parent", log)
        parent.add_component(RecordingComponent("first", log))
        parent.add_component(RecordingComponent("second", log))
        parent.add_child(RecordingEntity("child_a", log))
        parent.add_child(RecordingEntity("child_b", log))
        parent.set_up()
        log.clear()

        parent.tear_down()

        assert log == [
            "parent.tear_down",
            "child_b.tear_down",
            "child_a.tear_down",
            "second.tear_down",
            "first.tear_down",
        ]

    def test_components_are_destroyed(self) -> None:
        entity = RecordingEntity("e", [])
        component = RecordingComponent("c", [])
        entity.add_component(component)
        entity.set_up()

        entity.tear_down()

        assert component.state is ObjectState.DESTROYED
