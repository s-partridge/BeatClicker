# BeatClicker Game Engine Architecture

## Executive Summary

This document describes a **full architectural conversion** of BeatClicker from a monolithic
Game class into a proper game engine structure. The original codebase had all logic crammed
into `game.py` (~500+ lines) with inconsistent patterns across UI elements. This refactor
separates concerns into distinct layers: Engine, Systems, GameMode, GameElements, State,
and Static Data.

**Goal**: `game.py` is replaced by a `BCScaffold` that registers systems with the engine
and provides the starting `BCGameMode`. The Engine owns the main loop and all system
lifecycle management. The active GameMode owns all game elements — managers, controllers,
and widgets — and is responsible for updating and rendering them. The Engine is fully
agnostic—it could run a game with a window, a headless server, or anything else depending
on what's registered.

The Engine maintains:
- **Systems registry**: Infrastructure (WindowSystem, AudioSystem)
- **Active GameMode**: Owns all game elements and drives the update/render cycle

**Diagram**: See `architecture-diagram.mmd` for a visual overview (Mermaid format).

---

## Layer Definitions

### 1. Scaffold

The Scaffold is a temporary bootstrapping object that wires a specific game into the engine.
It is created in `main.py`, calls `build(engine)`, and is then discarded. The engine never
knows it exists.

```python
class Scaffold(ABC):
    def build(self, engine: "Engine") -> None:  # Sealed. Calls hooks in order.
        self._initialize_systems(engine)
        self._initialize_game(engine)
        self._configure_game(engine)

    def _initialize_systems(self, engine: "Engine") -> None: ...  # Register systems
    def _initialize_game(self, engine: "Engine") -> None: ...     # Create and set starting mode
    def _configure_game(self, engine: "Engine") -> None: ...      # Post-system configuration
```

`build()` is sealed and calls hooks in a guaranteed order. Systems must exist before the
game mode is created, so `_initialize_systems` always runs first. Subclasses override only
the hooks they need. No `super()` calls required.

```python
# main.py
scaffold = BCScaffold()
scaffold.build(engine)
engine.run()
```

**BCScaffold** (`core/bc_scaffold.py`) is the BeatClicker concrete implementation. It
registers BCAudioSystem and WindowSystem, creates and sets the initial BCGameMode, and
loads save data.

**Scaffold does NOT**:
- Persist after `build()` completes
- Know what a click "means" (that's PlayerController)
- Own game state after setup (that belongs to GameMode and its elements)
- Get called by the engine (the engine never sees it)

### 2. Engine

The Engine is reusable infrastructure that runs any game:
- Maintains a Systems registry (infrastructure), keyed by ID
- Owns the active GameMode, which drives all game-element logic
- Owns the Chrono timing system for delta time measurement
- Runs the main loop: `handle_events() → active_mode.update(dt) → active_mode.render(surface) → window_system.flip()`
- Calls lifecycle hooks on systems
- Fully agnostic—makes no assumptions about what systems or mode are registered
- All timing uses **float seconds** (dt parameter in update() is always seconds)

```python
class Engine:
    _systems: dict[int, System]             # Registry keyed by system_id
    _active_mode: GameMode | None           # Currently active game mode
    chrono: Chrono                          # Timing system (created in __init__)
    def register_system(self, system: System) -> None
    def set_mode(self, mode: GameMode) -> None   # Exits current mode, enters new one
    def set_up(self) -> None               # Initialize all registered systems
    def get_system_by_id(self, system_id: int) -> System
    def get_system_by_name(self, name: str) -> System
    def get_systems_by_type(self, system_type: type) -> list[System]
    def run(self) -> None                  # Calls set_up(), then runs main loop
    def tear_down(self) -> None            # Exit active mode, tear down systems
```

Any game should only ever have one Engine. The single engine should be module-accessible,
instantiated the first time the module is loaded.

### 3. GameMode

GameMode defines a distinct phase of the game (gameplay, main menu, pause screen, etc.).
The Engine owns the active GameMode. When a mode is activated, it sets up its elements.
When deactivated, it tears them down. Different modes can coexist without knowing about
each other.

```python
class GameMode(ABC):
    _elements: list[GameElement]           # Top-level elements owned by this mode

    def enter(self) -> None:               # Sealed. Sets up elements, calls _on_enter()
    def exit(self) -> None:                # Sealed. Calls _on_exit(), tears down elements
    def update(self, dt: float) -> None:   # Traverses element tree, respects active/updatable flags
    def render(self, surface) -> None:     # Traverses element tree, respects active/renderable flags
    def handle_event(self, event) -> bool: # Distributes events to elements

    def _on_enter(self) -> None: ...       # Override to create and register elements
    def _on_exit(self) -> None: ...        # Override for cleanup before teardown
```

`enter()` and `exit()` are sealed. The base class guarantees elements are set up before
`_on_enter()` runs and torn down after `_on_exit()`. Subclasses never call `super()`.

GameMode owns its elements — managers, controllers, and widgets all live here. The engine
never touches elements directly. Switching modes tears down the old mode's elements and
sets up the new mode's elements automatically.

### 4. Systems

Systems are infrastructure—reusable building blocks that could work in any game.
They register with the Engine and declare which lifecycle hooks they implement
via `get_hooks()`. The Engine only calls hooks for subscribed systems.

```python
class System(ABC):
    _system_id : int            # Unique system identifier, set on creation
    system_name : str           # Name for a system, not unique, editable
    def get_hooks(self) -> list[str]  # Declare implemented hooks
    def set_up(self) -> None:   # Acquire resources (optional)
    def update(self, dt: float) -> None:  # dt in seconds (optional)
    def render(self) -> None:   # Called each frame (optional)
    def handle_event(self, event) -> bool:  # Return True if consumed (optional)
    def tear_down(self) -> None:  # Release resources (optional)
```

**Lifecycle separation**: `__init__` stores configuration (no side effects, no external
resources). `set_up` acquires resources and connects to hardware. This allows all
systems to be constructed before any are initialized.

**Hook subscription**: Systems declare hooks via `get_hooks()` returning a list like
`["set_up", "update", "render", "handle_event", "tear_down"]`. Engine only calls
hooks the system subscribes to—no wasted calls to empty functions.

| System | Location | Responsibility |
|--------|----------|----------------|
| **Chrono** | `engine/systems/` | Timing system (delta time, frame limiting) |
| **EventDispatcher** | `engine/systems/` | Pub/sub event channels for decoupled communication |
| **WindowSystem** | `engine/systems/` | PyGame window, surface management, display flip |
| **AudioSystem** | `engine/systems/` | FluidSynth wrapper, note playback, soundfonts |

#### WindowSystem API

```python
class WindowSystem(System):
    def __init__(self, width: int, height: int, title: str):
        ...

    def get_hooks(self) -> list[str]:
        return ["set_up", "render", "handle_event", "tear_down"]

    @property
    def surface(self) -> pygame.Surface:
        # Returns the display surface

    def set_up(self) -> None:
        # Initialize pygame display
        # Subscribe to paint_register, paint_unregister, paint_reorder channels

    def render(self) -> None:
        # Iterate z-sorted paint list bottom-to-top
        # Check visible before drawing each widget
        # Flip display

    def handle_event(self, event) -> bool:
        # Handle window-level events (QUIT, resize)

    def tear_down(self) -> None:
        # Cleanup pygame display
```

WindowSystem owns a z-sorted list of non-owning WidgetContext references. WidgetContexts
register and unregister by publishing paint events through the EventDispatcher on
`_on_set_up()`/`_on_tear_down()` — WindowSystem has no direct coupling to the element
tree. The `visible` flag on WidgetContext is checked at render time; hiding a context
does not require unregistration. WindowSystem calls `ctx.render(surface)` on each
visible context in z-order, then flips the display.

### 5. GameElements

GameElements are the entities that live inside a GameMode — managers, controllers,
widgets, and any other game objects with lifecycle and behavior. They form a tree:
each element can own child elements. Lifecycle cascades down the tree.

```python
class GameElement(ABC):
    _element_id: int               # Unique identifier, set on creation
    element_name: str              # Name, not unique, editable
    active: bool                   # When False, skips update/render for entire subtree
    updatable: bool                # Whether this element participates in update traversal
    renderable: bool               # Whether this element participates in render traversal
    _children: list[GameElement]   # Child elements owned by this element
    _components: list[Component]   # Components owned by this element

    def add_child(self, element: GameElement) -> None
    def add_component(self, component: Component) -> None

    def set_up(self) -> None:               # Sealed. Sets up components and children, calls _on_set_up()
    def _on_set_up(self) -> None: ...       # Override in subclasses

    def update(self, dt: float) -> None:    # If not active or not updatable, returns early.
    def _on_update(self, dt: float) -> None: ...  # Calls _on_update(), then recurses into children.

    def render(self, surface) -> None:      # If not active or not renderable, returns early.
    def _on_render(self, surface) -> None: ...    # Calls _on_render(), then recurses into children.

    def handle_event(self, event) -> bool:
    def _on_handle_event(self, event) -> bool: ...

    def tear_down(self) -> None:            # Sealed. Calls _on_tear_down(), tears down children and components.
    def _on_tear_down(self) -> None: ...
```

**Template Method pattern**: `set_up()` and `tear_down()` are sealed on the base class.
All lifecycle hooks are prefixed with `_on_` and are safe to override without `super()` calls.

**Tree traversal**: `update()` and `render()` traverse the child tree with early-exit pruning.
If `active` is False, the entire subtree is skipped. If `updatable` or `renderable` is False,
only that call type is skipped for that node — children may still participate independently.

**Parent-child communication**: A parent directly accesses and updates its children since
it owns them. Cross-element communication (unrelated branches of the tree) goes through
the event system.

**Subtypes**:

| Subtype | Default Flags | Responsibility |
|---------|---------------|----------------|
| **Manager** | updatable=True, renderable=False | Domain logic (Store, MusicController, ChainTracker) |
| **Controller** | updatable=True, renderable=False | User or AI input binding (PlayerController) |
| **WidgetContext** | updatable=True, renderable=True | Owns and renders a Widget subtree; a stacking context |

### 6. State (Pure Data)

State classes hold data. They may have helper functions but minimal logic.

| State | Persistence | Contents |
|-------|-------------|----------|
| **PlayerState** | Saved to disk | notes, inventory (Dict[str, int]), calibration_offset |
| **SessionState** | Runtime only | chain_tracker (resets each launch) |

### 7. Static Data

**Catalog**: Dict[str, Instrument] loaded once at startup from `config/instruments.json`.
Immutable reference data for instrument definitions (costs, MIDI config, etc.).

---

## Widget Hierarchy

Widgets are **not** GameElement subtypes. They exist in a parallel hierarchy, owned and
managed by WidgetContexts. The two hierarchies are cleanly separated: the GameElement tree
handles lifecycle and update; the Widget tree handles rendering and interaction.

**WidgetContext** bridges the two worlds. It is a GameElement subtype that owns a root
Widget, manages UI event dispatch, and registers with WindowSystem via paint events.
Each WidgetContext is a stacking context — a self-contained visual layer with its own
z-position in the global paint list.

### Widget Base Class

```python
class Widget(ABC):
    z_index: int            # Position within owning Container's z-order
    visible: bool           # Whether this widget is drawn
    enabled: bool           # Whether this widget is interactive
    _widget_context: WidgetContext  # Direct reference to owning WidgetContext

    def update(self, dt: float) -> None: ...        # State changes
    def draw(self, surface: Surface) -> None: ...   # Abstract: visual output
    def handle_event(self, event) -> bool: ...      # Input handling
    def fire_event(self, event_name: str, **params) -> None:
        # Calls _widget_context.receive_event(self, event_name, **params) directly
```

`_widget_context` is set by Container when a widget is added to the tree. Widgets are
owned outright — there is no dynamic context-switching for ordinary widgets.

### Widget Class Hierarchy

```
Widget (ABC)                     # Standalone — NOT a GameElement
├── Container (ABC)              # Owns children, propagates _widget_context
│   └── Panel                    # Concrete (engine/widgets/widgets.py)
│       ├── StorePanel           # (ui/)
│       ├── MenuTab              # (ui/)
│       └── CalibrationPanel     # (ui/)
├── ReadOnlyView (ABC)           # Display-only, no-op handle_event
│   └── Label                    # Concrete (engine/widgets/widgets.py)
│       ├── CurrencyDisplay      # (ui/)
│       └── ChainDisplay         # (ui/)
└── Button                       # Concrete clickable widget (engine/widgets/widgets.py)
```

### Container Behavior
- Maintains `_children: list[Widget]` sorted by z_index
- `add_child(child)`: Adds child, propagates `_widget_context` reference down to child
- `draw(surface)`: Draws self, then draws children in z-order (bottom-first)
- `handle_event(event)`: Routes to children in reverse z-order (top-first), stops on first consumer
- `update(dt)`: Cascades to all children

### ReadOnlyView Behavior
- `handle_event()`: Always returns False (never consumes)
- `update(dt)`: No-op by default (override for animations)

### WidgetContext (GameElement subtype)

```python
class WidgetContext(GameElement):
    visible: bool                              # Whether the entire context is drawn
    _root: Widget                              # Root widget (typically a Container)
    _handlers: dict[tuple[Widget, str], Callable]  # (widget, event_name) → handler

    def register_handler(self, widget: Widget, event_name: str, handler: Callable) -> None
    def receive_event(self, widget: Widget, event_name: str, **params) -> None

    def _on_set_up(self) -> None:    # Publishes paint_register
    def _on_tear_down(self) -> None: # Publishes paint_unregister
    def _on_update(self, dt) -> None:         # Delegates to _root.update(dt)
    def _on_render(self, surface) -> None:    # If visible: calls _root.draw(surface)
    def _on_handle_event(self, event) -> bool: # Delegates to _root.handle_event(event)
```

WidgetContext wires handlers at construction time by holding direct Widget references.
The dispatch table keys on the Widget instance (object identity), not a separate ID.

### UI Event Flow

Widget fires `fire_event(event_name, **params)` → WidgetContext receives it via
`receive_event(widget, event_name, **params)` → dispatch table lookup → handler called.

This is point-to-point, not broadcast. UI events do **not** go through EventDispatcher.

### Multiple WidgetContexts per GameMode

Each major UI area has its own concrete WidgetContext subclass — registered as a
GameElement with BCGameMode. For BeatClicker:

| WidgetContext | Owns |
|---|---|
| `GameHUDContext` | CurrencyDisplay, BeatIcon, ChainDisplay, TempoBar |
| `StoreContext` | StorePanel |
| `MenuContext` | MenuTab, CalibrationPanel |

Z-ordering between contexts is managed by WindowSystem's paint list. Each context
has a z_index that determines its global render position.

### Z-Index Assignments

```python
Z_BACKGROUND = 0      # Background elements
Z_CONTENT = 10        # Main content (TempoBar, BeatIcon)
Z_OVERLAY = 20        # Currency, Chain displays
Z_PANEL = 30          # StorePanel, CalibrationPanel
Z_MENU = 40           # MenuTab button
Z_DROPDOWN = 50       # MenuTab dropdown (when open)
Z_MODAL = 100         # Future: modal dialogs
```

---

## Lifecycle Flow

```
main.py
    │
    ├── scaffold = BCScaffold()
    └── scaffold.build(engine)
            │
            ├── _initialize_systems(engine)
            │       ├── engine.register_system(BCAudioSystem(...))
            │       └── engine.register_system(WindowSystem(...))
            │
            ├── _initialize_game(engine)
            │       └── engine.set_mode(BCGameMode(...))
            │
            └── _configure_game(engine)
                    └── (load save data, read config, etc.)

engine.run()
    │
    ├── Engine.set_up()
    │       └── For each registered system (in registration order):
    │               ├── BCAudioSystem.set_up() → Initialize FluidSynth, register instruments
    │               └── WindowSystem.set_up() → Initialize pygame display
    │
    ├── active_mode.enter()
    │       └── BCGameMode._on_enter():
    │               ├── Create managers (MusicController, Store, ChainTracker)
    │               ├── Create controllers (PlayerController)
    │               └── Create and arrange widgets (BeatIcon, StorePanel, etc.)
    │
    ▼
    [MAIN LOOP]
    │
    ├── dt = chrono.tick(60) → Returns float seconds
    │
    ├── _handle_events()
    │       ├── For each system with handle_event():
    │       │       └── WindowSystem handles QUIT, resize → returns True if consumed
    │       └── active_mode.handle_event(event)
    │               └── Distributes to elements (widgets consume, managers ignore)
    │
    ├── active_mode.update(dt)
    │       └── Traverses element tree (active=True, updatable=True elements only):
    │               ├── MusicController._on_update(dt) → Advances timing, manages patterns
    │               ├── ChainTracker._on_update(dt) → Updates combo state
    │               └── Widget._on_update(dt) → Animations, etc.
    │
    ├── active_mode.render(surface)
    │       └── Traverses element tree (active=True, renderable=True elements only):
    │               └── Widgets render in z-order
    │
    └── window_system.flip()
```

---

## Components

### Overview

Components are reusable pieces of functionality that attach to other objects (game elements,
etc.). They follow composition over inheritance—an element "has a" Broadcaster,
not "is a" Broadcaster.

This is NOT Entity-Component-System (ECS). In ECS, components are pure data and
systems provide all behavior. Here, components are self-contained objects with both
data and behavior, owned by other objects.

### Component Base Class

```python
class Component:
    def set_up(self) -> None:
        pass

    def tear_down(self) -> None:
        pass
```

All components inherit from Component. The GameElement base class manages
component lifecycle automatically:

- `_components` list initialized in base class
- `add_component()` adds to the list
- `tear_down()` iterates and tears down all components

Concrete classes just call `self.add_component(broadcaster)` and cleanup is automatic.

### Built-in Components

| Component | Location | Purpose |
|-----------|----------|---------|
| **Broadcaster** | `engine/components/` | Publishes events to channels |
| **Listener** | `engine/components/` | Subscribes to channels, tracks subscriptions |

---

## Event System

### Overview

The EventDispatcher provides decoupled communication. Publishers fire events on
named channels without knowing who's listening. Subscribers register for channels
without knowing who's publishing.

This solves the dangling reference problem: widgets don't hold references to managers,
they subscribe to event channels. When a manager is torn down, widgets simply stop
receiving events.

### EventDispatcher (System)

```python
class EventDispatcher(System):
    _channels: dict[str, dict[int, Callable]]  # channel → {sub_id: callback}
    _next_id: int

    def subscribe(self, channel: str, callback: Callable) -> int
    def unsubscribe(self, channel: str, subscription_id: int) -> None
    def publish(self, channel: str, **kwargs) -> None
```

- `subscribe()` returns a subscription ID, creates channel if needed
- `unsubscribe()` removes by channel + ID (O(1) lookup)
- `publish()` calls each listener with `**kwargs`. If the channel has no subscribers,
  logs a warning — this catches typos in channel names and wiring mistakes at the call site

### Broadcaster Component

```python
class Broadcaster(Component):
    def __init__(self, dispatcher: EventDispatcher):
        self._dispatcher = dispatcher

    def publish(self, channel: str, **kwargs) -> None:
        self._dispatcher.publish(channel, **kwargs)
```

Simple wrapper. Objects use Broadcaster without knowing EventDispatcher exists.

### Listener Component

```python
class Listener(Component):
    _dispatcher: EventDispatcher
    _subscriptions: list[tuple[str, int]]  # (channel, subscription_id)

    def __init__(self, dispatcher: EventDispatcher):
        self._dispatcher = dispatcher
        self._subscriptions = []

    def subscribe(self, channel: str, callback: Callable) -> None:
        sub_id = self._dispatcher.subscribe(channel, callback)
        self._subscriptions.append((channel, sub_id))

    def tear_down(self) -> None:
        for channel, sub_id in self._subscriptions:
            self._dispatcher.unsubscribe(channel, sub_id)
        self._subscriptions.clear()
```

Tracks subscriptions internally. Owner calls `tear_down()` and cleanup happens
automatically.

### Event Channels (Examples)

| Channel | Data | Publisher | Subscribers |
|---------|------|-----------|-------------|
| `beat_hit` | `timing, accuracy` | MusicController | ChainTracker, UI |
| `chain_changed` | `chain, multiplier` | ChainTracker | ChainDisplay |
| `notes_changed` | `notes` | PlayerState | CurrencyDisplay |
| `inventory_changed` | `inventory` | Store | StorePanel |
| `paint_register` | `widget_context, z_index` | WidgetContext (on set_up) | WindowSystem |
| `paint_unregister` | `widget_context` | WidgetContext (on tear_down) | WindowSystem |
| `paint_reorder` | `widget_context, z_index` | WidgetContext (on z-index change) | WindowSystem |

### Service Access

Systems can hold references to other systems directly. Systems always exist for
the lifetime of the engine, so dangling references aren't a concern. Game elements
look up systems via engine getter functions in `_on_set_up()`:

```python
class MusicController(Manager):
    def _on_set_up(self) -> None:
        self.audio = engine.get_system_by_name("BCAudioSystem")
        self.broadcaster = Broadcaster(engine.event_dispatcher)
        self.add_component(self.broadcaster)
```

---

## File Organization

```
src/beatclicker/
├── main.py                           # Entry point: scaffold.build(engine); engine.run()
│
├── engine/                           # REUSABLE ENGINE INFRASTRUCTURE
│   ├── __init__.py
│   ├── engine.py                     # Engine class - systems registry + active mode, runs loop
│   ├── system.py                     # System ABC - infrastructure lifecycle
│   ├── game_element.py               # GameElement ABC - tree node, lifecycle, capability flags
│   ├── game_mode.py                  # GameMode ABC - owns elements, drives update/render
│   ├── scaffold.py                   # Scaffold ABC - bootstrapping contract
│   ├── component.py                  # Component ABC - composable functionality
│   ├── widget.py                     # Widget ABC - renderable UI element (GameElement subtype)
│   ├── container.py                  # Widget subtype - owns children
│   ├── readonly_view.py              # Widget subtype - display only
│   ├── components/
│   │   ├── __init__.py
│   │   ├── broadcaster.py            # Publishes events
│   │   └── listener.py               # Subscribes to events
│   └── systems/
│       ├── __init__.py
│       ├── chrono.py                 # Timing system
│       ├── event_dispatcher.py       # Pub/sub event system
│       ├── window_system.py          # PyGame window, surface, display flip
│       └── audio_system.py           # FluidSynth wrapper
│
├── core/                             # GAME-SPECIFIC: SCAFFOLD + MODE + ELEMENTS + STATE + DATA
│   ├── __init__.py
│   ├── config.py                     # Path constants
│   │
│   │   # Bootstrapping
│   ├── bc_scaffold.py                # Scaffold: registers systems, sets starting mode
│   ├── bc_audio_system.py            # AudioSystem: loads soundfont + catalog instruments
│   ├── bc_game_mode.py               # GameMode: owns all BeatClicker game elements
│   │
│   │   # WidgetContexts (GameElement subtypes, own Widget subtrees)
│   ├── game_hud_context.py           # Owns CurrencyDisplay, BeatIcon, ChainDisplay, TempoBar
│   ├── store_context.py              # Owns StorePanel
│   └── menu_context.py              # Owns MenuTab, CalibrationPanel
│   │
│   │   # Managers (GameElement subtype)
│   ├── music_controller.py           # Manager: beat/pattern coordination
│   ├── store.py                      # Manager: pricing, transactions
│   ├── chain_tracker.py              # Manager: chain/combo logic
│   │
│   │   # Controllers (GameElement subtype)
│   ├── player_controller.py          # Controller: handles user input
│   │
│   │   # Internal to MusicController
│   ├── beat_tracker.py               # Beat timing logic
│   ├── pattern_manager.py            # Pattern generation
│   │
│   │   # State (pure data)
│   ├── player_state.py               # Data: notes, inventory, calibration
│   ├── session_state.py              # Data: runtime state
│   │
│   │   # Supporting modules
│   ├── catalog.py                    # load_catalog() → Dict[str, Instrument]
│   ├── instrument.py                 # Instrument data class
│   ├── beat.py                       # Beat data class
│   ├── save_manager.py               # Save/load player state to disk
│   ├── measure_tracker.py            # Measure/phrase tracking
│   └── music_theory.py               # Scale, chord helpers
│
└── ui/                               # GAME-SPECIFIC WIDGETS (View layer)
    ├── __init__.py
    ├── beat_icon.py
    ├── tempo_bar.py
    ├── store_panel.py                # Extends engine.Panel
    ├── menu_tab.py                   # Extends engine.Panel
    ├── calibration_panel.py          # Extends engine.Panel
    ├── currency_display.py           # Extends engine.Label
    └── chain_display.py              # Extends engine.Label
```

### Engine vs Game-Specific

The `engine/` folder contains **reusable infrastructure** that could be used for any game:

| Module | Purpose |
|--------|---------|
| `engine/engine.py` | Engine class - systems registry, active mode, main loop |
| `engine/system.py` | System ABC - infrastructure lifecycle hooks |
| `engine/game_element.py` | GameElement ABC - tree node, lifecycle, capability flags |
| `engine/game_mode.py` | GameMode ABC - owns elements, drives update/render |
| `engine/scaffold.py` | Scaffold ABC - bootstrapping contract |
| `engine/component.py` | Component ABC - composable functionality base |
| `engine/components/broadcaster.py` | Publishes events to channels |
| `engine/components/listener.py` | Subscribes to channels, tracks subscriptions |
| `engine/widgets/widget.py` | Widget ABC - standalone UI element (not a GameElement) |
| `engine/widgets/container.py` | Widget subtype for widgets that own children |
| `engine/widgets/readonly_view.py` | Widget subtype for display-only widgets |
| `engine/widgets/widget_context.py` | WidgetContext - GameElement that owns a Widget subtree |
| `engine/systems/chrono.py` | Timing system - delta time, frame limiting |
| `engine/systems/window_system.py` | PyGame window, surface management, display flip |
| `engine/systems/audio_system.py` | FluidSynth wrapper (reusable for soundfont-based games) |

Everything in `core/` and `ui/` is BeatClicker-specific.

### File Changes Summary (Phases 8+)

| Old Location | New Location | Reason |
|--------------|--------------|--------|
| `engine/actor.py` | `engine/game_element.py` | Renamed Actor → GameElement |
| `game.py` | `core/bc_scaffold.py` + `core/bc_game_mode.py` | Split bootstrapping from element ownership |
| (new) | `engine/game_mode.py` | GameMode ABC |
| (new) | `engine/scaffold.py` | Scaffold ABC |

---

## Migration Phases

### Phase 1: Engine Core ✅

Create the core engine infrastructure:

1. Create `engine/` directory structure with `systems/` and `components/` subfolders
2. Create `engine/system.py` - System ABC with lifecycle hooks
3. Create `engine/actor.py` - Actor ABC with lifecycle hooks
4. Create `engine/engine.py` - Engine class (systems + actors registries, runs loop)
5. Create `engine/component.py` - Component ABC with lifecycle hooks
6. Create `engine/systems/event_dispatcher.py` - Pub/sub event system
7. Create `engine/components/broadcaster.py` - Event publisher component
8. Create `engine/components/listener.py` - Event subscriber component
9. Create `engine/systems/window_system.py` - PyGame window management
10. Move `core/audio_manager.py` → `engine/systems/audio_system.py`
11. Add re-export alias at old audio_manager location for backward compatibility

### Phase 2: Widget Infrastructure ✅

Create the widget hierarchy:

1. Create `engine/widgets/` subfolder
2. Create `engine/widgets/widget.py` - Widget ABC with z_index, visible, enabled
3. Create `engine/widgets/container.py` - Container base class (Widget subtype)
4. Create `engine/widgets/readonly_view.py` - ReadOnlyView base class (Widget subtype)
5. Migrate `ui/components.py` → `engine/widgets/widgets.py` (Label, Panel, Button)

### Phase 3: Actors ✅

Create game entity actors:

1. Create `core/player_controller.py` - Actor: handles user input
2. Create `core/store.py` - Actor: pricing, transactions
3. Rename `core/music_state.py` → `core/music_controller.py`, convert to Actor
4. Convert `core/chain_tracker.py` to Actor
5. Create `core/session_state.py` - Runtime state data

### Phase 4: Widget Migration ✅

Migrate UI widgets to extend concrete base classes:

1. Migrate StorePanel to extend Panel
2. Migrate MenuTab to extend Panel
3. Migrate CalibrationPanel to extend Panel
4. Migrate CurrencyDisplay to extend Label
5. Migrate ChainDisplay to extend Label

### Phase 5: Event Integration ✅

Wire up event-based communication for **state change broadcasts only**. UI action callbacks
(button clicks) remain as direct function calls until Phase 6 when actors take over.

**State Change Events** (one-to-many broadcasts):

1. `notes_changed` - Published when PlayerState currency changes
2. `chain_changed` - Published when ChainTracker combo changes
3. `inventory_changed` - Published when instruments are purchased
4. `beat_resolved` - Convert MusicController callback to event

### Phase 6: Refactor Game ✅

Convert Game to pure setup:

1. Game creates Engine instance
2. Game creates and registers all systems with Engine
3. Game creates and registers all actors with Engine
4. Game calls engine.run() - Engine owns the main loop
5. Remove main loop from Game entirely

### Phase 7: Cleanup ✅

1. Remove obsolete wrapper functions from Game
2. Remove old callback patterns
3. Remove temporary import aliases
4. Verify Game is ~50-100 lines (setup only)
5. Verify engine/ has no imports from core/ or ui/

### Phase 8: GameElement, GameMode, and Scaffold ✅

1. Rename `engine/actor.py` → `engine/game_element.py`; rename `Actor` → `GameElement`;
   add `updatable`, `renderable`, `active` flags and `_children` list with `add_child()`;
   update all imports across the codebase
2. Create `engine/game_mode.py` — GameMode ABC with sealed `enter()`/`exit()`,
   `_on_enter()`/`_on_exit()` hooks, `update()`, `render()`, `handle_event()`
3. Create `engine/scaffold.py` — Scaffold ABC with sealed `build(engine)` calling
   `_initialize_systems()`, `_initialize_game()`, `_configure_game()` in order
4. Update Engine: remove actor registry; add `_active_mode` and `set_mode()`; update run
   loop to delegate `update()`/`render()` to active mode; `tear_down()` calls `active_mode.exit()`
5. Update WindowSystem: remove `set_root()` and widget tree management; add `surface`
   property and `flip()`; update `get_hooks()` accordingly
6. Create `core/bc_game_mode.py` — BCGameMode absorbs all element creation from `game.py`:
   managers (MusicController, Store, ChainTracker), controllers (PlayerController), widgets
7. Create `core/bc_scaffold.py` — BCScaffold absorbs system registration and save data
   loading from `game.py`
8. Update `main.py` to: `scaffold = BCScaffold(); scaffold.build(engine); engine.run()`
9. Delete `game.py`

### Phase 9: WidgetContext Architecture

1. Rewrite `engine/widgets/widget.py` — Widget is a standalone ABC (no GameElement
   inheritance). Keeps `z_index`, `visible`, `enabled`, `update(dt)`, `draw(surface)`,
   `handle_event(event)`. Adds `_widget_context` reference and `fire_event(event_name,
   **params)` which calls `_widget_context.receive_event(self, event_name, **params)`
2. Rewrite `engine/widgets/container.py` — `_children: list[Widget]` (z-sorted).
   `add_child()` propagates `_widget_context` to the new child. `draw()` draws self then
   children in z-order. No GameElement ancestry.
3. Create `engine/widgets/widget_context.py` — `WidgetContext(GameElement)` with
   `visible`, `_root: Widget`, dispatch table `dict[tuple[Widget, str], Callable]`,
   `register_handler()`, `receive_event()`. `_on_set_up()` publishes `paint_register`.
   `_on_tear_down()` publishes `paint_unregister`. Delegates `_on_update`, `_on_render`,
   `_on_handle_event` to `_root`.
4. Update `engine/systems/window_system.py` — subscribe to `paint_register`,
   `paint_unregister`, `paint_reorder` in `_on_set_up()`. Maintain z-sorted paint list
   of WidgetContexts. `render()` iterates list: checks `ctx.visible`, calls
   `ctx.render(surface)`, then flips.
5. Update all concrete widget classes (`Label`, `Button`, `Panel`, `ReadOnlyView`,
   and all `ui/` subclasses) — remove GameElement ancestry; ensure `update()`, `draw()`,
   `handle_event()` signatures match new Widget base.
6. Create concrete WidgetContext subclasses in `core/`:
   - `GameHUDContext` — owns CurrencyDisplay, BeatIcon, ChainDisplay, TempoBar
   - `StoreContext` — owns StorePanel
   - `MenuContext` — owns MenuTab, CalibrationPanel
7. Update `core/bc_game_mode.py` — `_on_enter()` creates and registers the concrete
   WidgetContexts as GameElements instead of building root_panel directly.
8. Update `engine/__init__.py` to export `WidgetContext`.

### Phase 10: Lifecycle Template Method Pattern

1. Seal `set_up()` and `tear_down()` on `GameElement`; verify `_on_set_up()` and
   `_on_tear_down()` hooks are complete (partially done for Actor — verify and finalize)
2. Same pattern on `System` for all hooks (`_on_set_up`, `_on_update`, `_on_render`,
   `_on_handle_event`, `_on_tear_down`)
3. Same pattern on `Widget` for all hooks
4. Rename all `set_up()` overrides in managers, controllers, systems, and widgets
   to `_on_set_up()`; remove all `super()` calls
5. Fix `immediate` logic inversion in `Engine.register_actor()` if still present
   after Phase 8 refactor

---

## Key Design Decisions

### Why Engine + Systems Instead of Monolithic Game?

The original Game class did everything: owned the window, ran the loop, managed UI, handled
input, tracked state. This led to a 500+ line monolith that was hard to test, modify, or reuse.

The Engine pattern separates concerns:
- **Engine**: Reusable loop runner and system container
- **Systems**: Self-contained units of infrastructure
- **Scaffold**: Just configuration/bootstrapping

Benefits:
- Engine is reusable across projects
- Systems are testable in isolation
- Adding features means adding elements to a mode, not modifying a monolith
- Engine is agnostic—could run a windowed game, headless server, or anything else

### Why GameMode?

Without GameMode, the engine directly owns game elements — but game elements are
scene-dependent. A main menu and a gameplay session need entirely different elements.
GameMode provides a clean boundary: switching modes tears down one set of elements
and sets up another, with no special casing required anywhere.

### Why GameElement?

GameElements are the entities inside a mode. The tree structure (elements owning children)
allows logical and visual concerns to be organized hierarchically: a game object can own
its rendered representation as a child, decoupling the rendering from the logic. The
`updatable`/`renderable`/`active` flags let the traversal skip irrelevant branches without
adding special cases to the engine.

**Subtypes** (Manager, Controller, Widget) express intent rather than enforcing hard
technical distinctions. The engine treats them all as GameElements.

### Why Scaffold?

There was no formal contract for how a game wires itself into the engine. Scaffold
formalizes that bootstrapping step. It's temporary — created in `main.py`, used once,
and discarded — which accurately reflects what bootstrapping is. The sealed `build()`
with ordered hooks guarantees systems exist before the game mode tries to use them.

### Why WidgetContext, Not Widget-as-GameElement?

Widgets and GameElements represent two distinct hierarchies with different concerns.
GameElements form a lifecycle tree: set_up, update, tear_down cascade top-down.
Widgets form a visual tree: draw calls cascade through Containers, z-ordering is local,
and event routing is input-driven. Merging them creates two parallel traversals on the
same tree — GameMode traverses for update, WindowSystem traverses for draw — which
conflict on z-ordering and stacking.

WidgetContext resolves this cleanly. It is a GameElement (lifecycle, update) that owns
a Widget subtree (visual, draw). Each WidgetContext is a stacking context: WindowSystem
manages their global z-order via the paint list; each context manages its own internal
z-order through Container. Widgets fire UI events directly to their owning WidgetContext
via a dispatch table — no EventDispatcher involvement.

---

## Future Improvements

### MenuTab Modal Conversion

**Current Implementation**: MenuTab's "dropdown" menu is not a true dropdown or child widget.
It's an overlay that renders in the center of the screen, conditionally drawn when `menu_open`
is True.

**Future Work**: Convert MenuTab's overlay to a proper modal dialog pattern:
- Create a Modal widget that extends Container
- Modals should be rendered at Z_MODAL level (z_index=100)
- Modal should handle backdrop clicks to close
- MenuTab should create/destroy or show/hide the modal instead of toggling a flag

### Particle Systems

A future ParticleSystem would:
- Register with Engine as a single System
- Internally store particles in contiguous arrays: positions[], velocities[], lifetimes[]
- Use **NumPy for vectorized update math**
- Blit sprites at each position in render()

### GameElement Tree Optimization

Currently the tree traversal checks `active`/`updatable`/`renderable` lazily at each node.
For large trees with many inactive branches, an eager propagation approach would be more
efficient: maintain a `has_active_descendants` flag that updates when children change state,
allowing entire subtrees to be skipped without visiting them.

---

## Verification Checklist

### After Each Phase
- [ ] Game runs without errors
- [ ] Clicks register and award notes correctly
- [ ] Purchases work (affordability check, deduction, inventory update)
- [ ] Audio plays on beats
- [ ] Save/load works
- [ ] No regressions in behavior

### Final State
- [ ] `game.py` is deleted; BCScaffold and BCGameMode in `core/` own all setup
- [ ] `main.py` is three lines: create scaffold, build, run
- [ ] Engine is a module-accessible singleton
- [ ] Engine owns Systems registry and active GameMode only
- [ ] Engine run loop delegates update/render to active mode
- [ ] Active mode owns all game elements (managers, controllers, widgets)
- [ ] Game logic lives in GameElements (Store, MusicController, ChainTracker, PlayerController)
- [ ] State is pure data (PlayerState, SessionState)
- [ ] Widgets are GameElement subtypes with renderable=True
- [ ] Widget z-index ordering works correctly
- [ ] GameElement tree traversal respects active/updatable/renderable flags
- [ ] No circular dependencies between layers
- [ ] `engine/` has NO imports from `core/` or `ui/` (reusability check)
- [ ] Engine is fully agnostic (no game-specific code)
