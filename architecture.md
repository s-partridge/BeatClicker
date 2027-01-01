# BeatClicker Game Engine Architecture

## Overview

BeatClicker is built on a custom game engine that separates concerns into distinct
layers: Engine, Systems, GameMode, Entities, and a parallel Widget hierarchy.
The Engine is fully agnostic — it could run any game depending on what Systems and
GameMode are registered. All game-specific code lives in `core/` and `ui/`.

**Diagram**: See `architecture-diagram.mmd` for a visual overview (Mermaid format).

---

## Layer Definitions

### 1. Scaffold

The Scaffold is a temporary bootstrapping object that wires a specific game into the
engine. It is created in `main.py`, calls `build(engine)`, and is then discarded.
The engine never knows it exists.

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

`build()` is sealed and calls hooks in a guaranteed order. Systems must exist before
the game mode is created, so `_initialize_systems` always runs first. Subclasses
override only the hooks they need, calling `super()` at the start of each override.

**BCScaffold** (`core/bc_scaffold.py`) is the BeatClicker concrete implementation.
It registers WindowSystem, RenderSystem, and BCAudioSystem, creates and sets the initial BCGameMode,
and loads save data.

**Scaffold does NOT**:
- Persist after `build()` completes
- Know what a click "means" (that's PlayerController)
- Own game state after setup (that belongs to GameMode and its entities)
- Get called by the engine (the engine never sees it)

---

### 2. Engine

The Engine is reusable infrastructure that runs any game:
- Maintains a Systems registry (infrastructure), keyed by ID
- Owns the active GameMode, which drives all entity logic
- Owns the Chrono timing system for delta time measurement
- Runs the main loop: `handle_events() → active_mode.update(dt) → system render hooks`
- Calls lifecycle hooks on systems
- Fully agnostic — makes no assumptions about what systems or mode are registered
- All timing uses **float seconds** (dt parameter in update() is always seconds)

```python
class Engine:
    _systems: dict[int, System]             # Registry keyed by system_id
    _active_mode: GameMode | None           # Currently active game mode
    chrono: Chrono                          # Timing system (created in __init__)
    event_dispatcher: EventDispatcher       # Pub/sub system (created in __init__)

    def register_system(self, system: System) -> None
    def set_mode(self, mode: GameMode) -> None   # Exits current mode, enters new one
    def set_up(self) -> None               # Initialize all registered systems
    def get_system_by_id(self, system_id: int) -> System
    def get_system_by_name(self, name: str) -> System
    def get_systems_by_type(self, system_type: type) -> list[System]
    def run(self) -> None                  # Calls set_up(), then runs main loop
    def tear_down(self) -> None            # Exit active mode, tear down systems
```

`Chrono` and `EventDispatcher` are created by Engine in `__init__` and exposed as
named attributes. All other systems are registered by Scaffold.

Any game should only ever have one Engine. The single engine should be module-accessible,
instantiated the first time the module is loaded.

---

### 3. GameMode

GameMode defines a distinct phase of the game (gameplay, main menu, pause screen, etc.).
The Engine owns the active GameMode. When a mode is activated, it sets up its entities.
When deactivated, it tears them down.

```python
class GameMode(ABC):
    _entities: list[Entity]                # Top-level entities owned by this mode

    def register_entity(self, entity: Entity) -> None
    def enter(self) -> None:               # Sealed. Calls _on_enter(), then sets up entities
    def exit(self) -> None:                # Sealed. Calls _on_exit(), tears down entities
    def update(self, dt: float) -> None:   # Traverses entity tree, respects active/updatable
    def handle_event(self, event) -> bool: # Distributes events to entities in reverse order

    def _on_enter(self) -> None: ...       # Override to create and register entities
    def _on_exit(self) -> None: ...        # Override for cleanup before teardown
```

`enter()` and `exit()` are sealed. Hook overrides call `super()`: first in `_on_enter()`, last in `_on_exit()`.

GameMode owns its entities — managers, controllers, and widget contexts all live here.
The engine never touches entities directly. Switching modes tears down the old mode's
entities and sets up the new mode's entities automatically.

GameMode has no rendering responsibility. Painting is handled entirely by the Systems
layer — specifically RenderSystem's paint list, which WidgetContexts populate
autonomously via the EventDispatcher.

---

### 4. Systems

Systems are infrastructure — reusable building blocks that could work in any game.
They register with the Engine and implement lifecycle hooks as needed.

```python
class System(ABC):
    _system_id: int             # Unique system identifier, set on creation
    system_name: str            # Name for a system, not unique, editable

    def set_up(self) -> None:              # Sealed. Calls _on_set_up().
    def _on_set_up(self) -> None: ...      # Override to acquire resources
    def update(self, dt: float) -> None:   # dt in seconds (override directly)
    def render(self) -> None:              # Called each frame (override directly)
    def handle_event(self, event) -> bool: # Return True if consumed (override directly)
    def tear_down(self) -> None:           # Sealed. Calls _on_tear_down().
    def _on_tear_down(self) -> None: ...   # Override to release resources
```

**Lifecycle separation**: `__init__` stores configuration (no side effects, no external
resources). `_on_set_up` acquires resources and connects to hardware. This allows all
systems to be constructed before any are initialized.

**Engine calls all hooks unconditionally** on all systems every frame. No subscription
mechanism — unused hooks are no-ops.

| System | Location | Responsibility |
|--------|----------|----------------|
| **Chrono** | `engine/systems/` | Timing system (delta time, frame limiting, time spent per phase) |
| **EventDispatcher** | `engine/systems/` | Pub/sub event channels for decoupled communication |
| **WindowSystem** | `engine/systems/` | PyGame window, display surface, presenting frames |
| **RenderSystem** | `engine/systems/` | Draws each frame: scene through the camera, then UI, then present |
| **UISystem** | `engine/systems/` | Offers input to the UI before anything else |
| **InputSystem** | `engine/systems/` | Maps bound keys, mouse buttons, and the wheel to named actions |
| **PickingSystem** | `engine/systems/` | Finds the entity at a point in the world |
| **AudioSystem** | `engine/systems/` | FluidSynth wrapper, note playback, soundfonts |

#### WindowSystem

WindowSystem owns the PyGame window and its display surface, and presents finished
frames. It does no drawing.

```python
class WindowSystem(System):
    @property
    def surface(self) -> pygame.Surface: ...    # Display surface (available after set_up)

    def flip(self) -> None: ...                 # Present the finished frame
```

#### RenderSystem

RenderSystem owns everything that is drawn. It is constructed with the WindowSystem it
draws into and must be registered after it. On `_on_set_up()`, it creates the default
camera and subscribes to `draw_register`, `draw_unregister`, `paint_register`,
`paint_unregister`, and `paint_reorder`.

Each frame, `render()` draws the whole frame in a fixed order that does not depend on
system registration order:

1. Clear the surface to the background color.
2. Scene pass: registered DrawComponents in layer order, through the camera.
3. UI pass: registered WidgetContexts in z-order, in screen space.
4. Present: `window.flip()`.

```python
class RenderSystem(System):
    @property
    def camera(self) -> CameraEntity: ...       # Default camera (available after set_up)

    def render(self) -> None:
        # Clear, draw scene, paint UI, present
```

#### AudioSystem

AudioSystem raises `AudioError` from `set_up()` if audio cannot start, which stops the
game. A game that can run without sound creates it without a soundfont path, calls
`initialize()` itself, and catches `AudioError`. Games that do not use AudioSystem do
not need FluidSynth installed.

---

### 5. Entities

Entities are the objects that live inside a GameMode — managers, controllers,
widget contexts, and any other game objects with lifecycle and behavior. They form
a tree: each entity can own child entities. Lifecycle cascades down the tree.

```python
class Entity(ABC):
    _entity_id: int                # Unique identifier, set on creation
    entity_name: str               # Name, not unique, editable
    active: bool                   # When False, skips update for entire subtree
    updatable: bool                # Whether this entity's components and _on_update() run
    _children: list[Entity]        # Child entities owned by this entity
    _components: list[Component]   # Components owned by this entity
    _state: ObjectState            # CREATED, READY, or DESTROYED

    def add_child(self, entity: Entity) -> None
    def add_component(self, component: Component) -> None

    def set_up(self) -> None:               # Sealed. Sets up components and children, calls _on_set_up()
    def _on_set_up(self) -> None: ...       # Override in subclasses

    def update(self, dt: float) -> None:    # If not active or not updatable, returns early.
    def _on_update(self, dt: float) -> None: ...

    def handle_event(self, event) -> bool:
    def _on_handle_event(self, event) -> bool: ...

    def tear_down(self) -> None:            # Sealed. Calls _on_tear_down(), tears down children and components.
    def _on_tear_down(self) -> None: ...
```

**Template Method pattern**: `set_up()` and `tear_down()` are sealed on the base class.
All lifecycle hooks are prefixed with `_on_`. Overrides call `super()` so every ancestor's hook runs: first in set-up hooks, last in tear-down hooks. The sealed entry points guarantee the base class's own work (state, cascades, component ownership) always runs; the `super()` calls extend that guarantee to intermediate classes. Base hooks are empty, so the call is always safe.

**Tree traversal**: `update()` traverses the child tree with early-exit pruning. If
`active` is False, the entire subtree is skipped.

**Parent-child communication**: A parent directly accesses and updates its children
since it owns them. Cross-entity communication goes through the EventDispatcher.

**Entities do not draw themselves.** Things in the world are drawn by DrawComponents, and
the UI by WidgetContexts. Both register with RenderSystem independently of the entity
tree traversal.

**Subtypes**:

| Subtype | Default Flags | Responsibility |
|---------|---------------|----------------|
| **Manager** | updatable=True | Domain logic (Store, MusicController, ChainTracker) |
| **SceneEntity** | updatable=True | Has a place in the world (CameraEntity, HexBoard) |
| **Controller** | updatable=True | Receives input actions and acts on a target (CameraController, QuitController) |
| **WidgetContext** | updatable=True | Owns and paints a Widget subtree; registers with RenderSystem |

---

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

Widgets are **not** Entity subtypes. They exist in a parallel hierarchy, owned
and managed by WidgetContexts. The Entity tree handles lifecycle and update;
the Widget tree handles painting and interaction.

### Widget Base Class

```python
class Widget(ABC):
    z_index: int            # Position within owning Container's z-order
    visible: bool           # Whether this widget is drawn
    enabled: bool           # Whether this widget is interactive
    _widget_context: WidgetContext  # Direct reference to owning WidgetContext

    def update(self, dt: float) -> None: ...
    def paint(self, surface: Surface) -> None: ...  # Abstract: visual output
    def handle_event(self, event) -> bool: ...
    def fire_event(self, event_name: str, **params) -> None:
        # Calls _widget_context.receive_event(self, event_name, **params)
```

`_widget_context` is set by Container when a widget is added to the tree.

### Widget Class Hierarchy

```
Widget (ABC)
├── Container (concrete)         # Owns children, propagates _widget_context
│   ├── Panel                    # (engine/widgets/widgets.py)
│   │   ├── StorePanel           # (ui/)
│   │   └── CalibrationPanel     # (ui/)
│   ├── MenuTab                  # (ui/)
│   ├── CurrencyDisplay          # (ui/)
│   └── ChainDisplay             # (ui/)
├── ReadOnlyView (ABC)           # Display-only, no-op handle_event
│   ├── Label                    # (engine/widgets/widgets.py)
│   └── TempoBar                 # (ui/)
├── Button                       # Concrete clickable widget (engine/widgets/widgets.py)
└── BeatIcon                     # (ui/)
```

### Container Behavior
- Maintains `_children: list[Widget]` sorted by z_index
- `add_child(child)`: Adds child, propagates `_widget_context` reference down to child
- `paint(surface)`: Paints self, then paints children in z-order (bottom-first)
- `handle_event(event)`: Routes to children in reverse z-order (top-first), stops on first consumer
- `update(dt)`: Cascades to all children

### WidgetContext (Entity subtype)

WidgetContext bridges the two hierarchies. It is an Entity that owns a root Widget,
manages UI event dispatch, and self-registers with RenderSystem via paint events.

```python
class WidgetContext(Entity):
    visible: bool                              # Whether the entire context is painted
    z_index: int                               # Global paint order in RenderSystem
    _root: Widget                              # Root widget (typically a Container)
    _handlers: dict[tuple[Widget, str], Callable]  # (widget, event_name) → handler

    def register_handler(self, widget: Widget, event_name: str, handler: Callable) -> None
    def receive_event(self, widget: Widget, event_name: str, **params) -> None
    def paint_context(self, surface: Surface) -> None  # Called by RenderSystem each frame

    def _on_set_up(self) -> None:    # Publishes paint_register
    def _on_tear_down(self) -> None: # Publishes paint_unregister
    def _on_update(self, dt) -> None:         # Delegates to _root.update(dt)
    def handle_ui_event(self, event) -> bool:  # Called by UISystem. Delegates to _root
    def covers_point(self, point) -> bool:     # Whether the UI blocks what is behind it
```

`paint_context(surface)` is the public contract between RenderSystem and WidgetContext.
RenderSystem calls it directly — it is not part of the Entity lifecycle traversal.
`visible` is checked inside `paint_context()`; a non-visible context is a no-op.

### UI Event Flow

Widget fires `fire_event(event_name, **params)` → WidgetContext receives it via
`receive_event(widget, event_name, **params)` → dispatch table lookup → handler called.

This is point-to-point, not broadcast. UI events do **not** go through EventDispatcher.

### Multiple WidgetContexts per GameMode

Each major UI area has its own concrete WidgetContext subclass registered with BCGameMode:

| WidgetContext | Owns |
|---|---|
| `GameHUDContext` | CurrencyDisplay, BeatIcon, ChainDisplay, TempoBar |
| `StoreContext` | StorePanel |
| `MenuContext` | MenuTab, CalibrationPanel |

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
            │       ├── engine.register_system(WindowSystem(...))
            │       ├── engine.register_system(RenderSystem(window_system))
            │       ├── engine.register_system(UISystem())
            │       ├── engine.register_system(InputSystem()), with ESC bound to "quit"
            │       └── engine.register_system(BCAudioSystem(...))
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
    │               ├── WindowSystem._on_set_up() → Initialize display
    │               ├── RenderSystem._on_set_up() → Create default camera, subscribe to draw and paint events
    │               ├── InputSystem._on_set_up() → Look up the EventDispatcher
    │               └── BCAudioSystem._on_set_up() → Initialize FluidSynth
    │
    ├── active_mode.enter()
    │       └── BCGameMode._on_enter():
    │               ├── Create managers (MusicController, Store, ChainTracker)
    │               ├── Create controllers (PlayerController)
    │               └── Create and set up widget contexts (GameHUDContext, StoreContext, MenuContext)
    │                       └── Each context publishes paint_register → RenderSystem adds to paint list
    │
    ▼
    [MAIN LOOP]
    │
    ├── dt = chrono.tick() → Holds target_fps, returns float seconds
    │       (each phase below runs inside chrono.measure(phase))
    │
    ├── _handle_events()
    │       ├── For each system: system.handle_event(event)
    │       │       ├── UISystem offers input to WidgetContexts, topmost first
    │       │       └── InputSystem publishes bound input as actions (ESC → "quit" → QuitController)
    │       └── active_mode.handle_event(event)
    │               └── Distributes to entities in reverse order (last registered = highest priority)
    │
    ├── active_mode.update(dt)
    │       └── Traverses entity tree (active=True, updatable=True entities only):
    │               ├── MusicController._on_update(dt) → Advances timing, manages patterns
    │               ├── ChainTracker._on_update(dt) → Updates combo state
    │               └── WidgetContext._on_update(dt) → Delegates to root widget
    │
    └── system render hooks
            ├── Chrono: no-op
            ├── EventDispatcher: no-op
            ├── WindowSystem: no-op
            ├── RenderSystem.render():
            │       ├── Backdrop: background and static DrawComponents, from a kept image
            │       ├── For each other DrawComponent in layer order: draw through the camera
            │       ├── For each WidgetContext in z-order: ctx.paint_context(surface)
            │       │       └── If visible: _root.paint(surface) → cascades through widget tree
            │       └── window.flip()
            └── BCAudioSystem: no-op
```

---

## Components

Components are reusable pieces of functionality owned by entities, systems, or other
components. They follow composition over inheritance — an entity "has a" Broadcaster,
not "is a" Broadcaster. A component does not know its owner; it receives what it
needs when created, and its owner drives its lifecycle.

```python
class Component:
    _state: ObjectState                    # CREATED, READY, or DESTROYED

    def set_up(self) -> None:              # Sealed. Calls _on_set_up(), marks READY
    def _on_set_up(self) -> None: ...
    def update(self, dt: float) -> None:   # Direct override
    def tear_down(self) -> None:           # Sealed. Calls _on_tear_down(), marks DESTROYED
    def _on_tear_down(self) -> None: ...
```

`Entity.add_component()` takes ownership. A component added before the entity is set up
is set up with it; one added during or after set-up is set up immediately. `Entity.set_up()`
sets up components before calling `_on_set_up()`, `Entity.update()` updates them before
`_on_update()`, and `Entity.tear_down()` tears them down in reverse order after children
are torn down.

| Component | Location | Purpose |
|-----------|----------|---------|
| **Broadcaster** | `engine/components/` | Publishes events to channels |
| **Listener** | `engine/components/` | Subscribes to channels, tracks subscriptions for auto-cleanup |
| **TransformComponent** | `engine/components/` | Position, rotation, and scale in the world |
| **CameraComponent** | `engine/components/` | Transform that converts between world points and screen pixels |
| **MotionComponent** | `engine/components/` | Moves a transform with simple physics |
| **DrawComponent** | `engine/components/` | Base class for anything drawn in the world |
| **HitboxComponent** | `engine/components/` | Area of an entity that PickingSystem can find |
| **HexPlacementComponent** | `engine/components/` | Where a piece is on a HexBoard |

---

## Event System

### EventDispatcher

```python
class EventDispatcher(System):
    def subscribe(self, channel: str, callback: Callable) -> int
    def unsubscribe(self, channel: str, subscription_id: int) -> None
    def publish(self, channel: str, **kwargs) -> None
```

- `subscribe()` returns a subscription ID; creates channel if needed
- `publish()` logs a warning if a channel has no subscribers (catches typos at the call site)

### Broadcaster Component

Simple wrapper. Objects publish without knowing EventDispatcher exists.

### Listener Component

Tracks subscription IDs internally. `tear_down()` unsubscribes all automatically.

### Event Channels

| Channel | Data | Publisher | Subscribers |
|---------|------|-----------|-------------|
| `beat_resolved` | `beat, had_successful_click, had_wrong_click` | MusicController | PlayerController |
| `chain_changed` | `chain, multiplier` | ChainTracker | ChainDisplay |
| `notes_changed` | `notes` | PlayerController, Store | CurrencyDisplay, StoreContext |
| `inventory_changed` | `instrument_id` | Store | StoreContext |
| `paint_register` | `widget_context, z_index` | WidgetContext (on set_up) | RenderSystem, UISystem |
| `paint_unregister` | `widget_context` | WidgetContext (on tear_down) | RenderSystem, UISystem |
| `paint_reorder` | `widget_context, z_index` | WidgetContext (on z-index change) | RenderSystem, UISystem |
| `draw_register` | `drawable` | DrawComponent (on set_up) | RenderSystem |
| `draw_unregister` | `drawable` | DrawComponent (on tear_down) | RenderSystem |
| `hitbox_register` | `hitbox` | HitboxComponent (on set_up) | PickingSystem |
| `hitbox_unregister` | `hitbox` | HitboxComponent (on tear_down) | PickingSystem |

### Service Access

Entities look up systems via engine getter functions in `_on_set_up()`:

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
│   ├── entity.py                     # Entity ABC - tree node, lifecycle, capability flags
│   ├── scene_entity.py               # SceneEntity - Entity with a root TransformComponent
│   ├── camera_entity.py              # CameraEntity - SceneEntity that views the world
│   ├── controller.py                 # Controller - Entity that acts on input actions
│   ├── hex_board.py                  # HexBoard - SceneEntity that pieces can be on
│   ├── turn_sequencer.py             # TurnSequencer - Entity that tracks turn order
│   ├── game_mode.py                  # GameMode ABC - owns entities, drives update/event cycle
│   ├── scaffold.py                   # Scaffold ABC - bootstrapping contract
│   ├── component.py                  # Component - composable functionality
│   ├── object_state.py               # ObjectState - lifecycle state enum
│   ├── asset_folders.py              # AssetFolders - finds asset files by name
│   ├── sprite.py                     # Sprite - image that can be tinted and outlined
│   ├── repeating_texture.py          # RepeatingTexture - image that repeats across an area
│   ├── components/
│   │   ├── broadcaster.py            # Publishes events
│   │   ├── listener.py               # Subscribes to events
│   │   ├── transform_component.py    # Position, rotation, and scale in 2D world space
│   │   ├── camera_component.py       # Transform that converts between world and screen
│   │   ├── motion_component.py       # Simple physics for moving a transform
│   │   ├── hitbox_component.py       # Area that can be picked with the pointer
│   │   ├── hex_placement_component.py  # Where a piece is on a hex board
│   │   ├── draw_component.py         # Base class for anything drawn in the world
│   │   └── *_draw_component.py       # Areas, hex grids, lines, polygons, and sprites
│   ├── controllers/                  # Controllers for cameras, quitting, and showing UI
│   ├── hex/                          # Hex grid math and search for reachable hexes
│   ├── hexmap/                       # Hex map file loading
│   ├── math/                         # Math value types (Vec2, Affine2D) and polygon functions
│   ├── systems/
│   │   ├── chrono.py                 # Timing system
│   │   ├── frame_timings.py          # Rolling record of recent frame times
│   │   ├── event_dispatcher.py       # Pub/sub event system
│   │   ├── window_system.py          # PyGame window and display flip
│   │   ├── render_system.py          # Draws the scene and UI each frame
│   │   ├── backdrop.py               # Kept image of static drawables, used by RenderSystem
│   │   ├── ui_system.py              # Gives the UI the first chance at input
│   │   ├── input_system.py           # Publishes named actions for bound input
│   │   ├── picking_system.py         # Finds the entity under the pointer
│   │   ├── audio_system.py           # FluidSynth wrapper
│   │   └── midi_instrument.py        # MIDI configuration for an instrument sound
│   └── widgets/
│       ├── widget.py                 # Widget ABC
│       ├── container.py              # Widget subtype - owns children
│       ├── readonly_view.py          # Widget subtype - display only
│       ├── widget_context.py         # WidgetContext - Entity that owns a Widget subtree
│       ├── frame_stats_context.py    # FrameStatsContext - performance overlay
│       └── widgets.py                # Concrete widgets: Label, Panel, Button
│
├── core/                             # GAME-SPECIFIC: SCAFFOLD + MODE + ENTITIES + STATE + DATA
│   ├── config.py                     # Path constants
│   ├── bc_scaffold.py                # Scaffold: registers systems, sets starting mode
│   ├── bc_audio_system.py            # AudioSystem: loads soundfont + catalog instruments
│   ├── bc_game_mode.py               # GameMode: owns all BeatClicker entities
│   ├── game_hud_context.py           # WidgetContext: CurrencyDisplay, BeatIcon, ChainDisplay, TempoBar
│   ├── store_context.py              # WidgetContext: StorePanel
│   ├── menu_context.py               # WidgetContext: MenuTab, CalibrationPanel
│   ├── music_controller.py           # Manager: beat/pattern coordination
│   ├── store.py                      # Manager: pricing, transactions
│   ├── chain_tracker.py              # Manager: chain/combo logic
│   ├── player_controller.py          # Controller: handles user input
│   ├── beat_tracker.py               # Beat timing logic (internal to MusicController)
│   ├── pattern_manager.py            # Pattern generation (internal to MusicController)
│   ├── player_state.py               # Data: notes, inventory, calibration
│   ├── session_state.py              # Data: runtime state
│   ├── catalog.py                    # load_catalog() → Dict[str, Instrument]
│   ├── instrument.py                 # Instrument data class
│   ├── beat.py                       # Beat data class
│   ├── save_manager.py               # Save/load player state to disk
│   ├── measure_tracker.py            # Measure/phrase tracking
│   └── music_theory.py               # Scale, chord helpers
│
└── ui/                               # GAME-SPECIFIC WIDGETS (View layer)
    ├── beat_icon.py
    ├── tempo_bar.py
    ├── store_panel.py
    ├── menu_tab.py
    ├── calibration_panel.py
    ├── currency_display.py
    └── chain_display.py
```

---

## Key Design Decisions

### Why Engine + Systems instead of a monolithic Game class?

The original `game.py` did everything: owned the window, ran the loop, managed UI,
handled input, tracked state — 500+ lines that were hard to test, modify, or reuse.

The Engine pattern separates concerns:
- **Engine**: Reusable loop runner and system container
- **Systems**: Self-contained units of infrastructure
- **Scaffold**: Temporary bootstrapping; discarded after `build()`

### Why GameMode?

Without GameMode, the engine directly owns entities — but entities are
scene-dependent. A main menu and a gameplay session need entirely different entities.
GameMode provides a clean boundary: switching modes tears down one set of entities
and sets up another, with no special casing anywhere.

### Why does GameMode have no painting responsibility?

Painting is decoupled from the entity tree entirely. WidgetContexts self-register
with RenderSystem via the EventDispatcher on `set_up` and self-unregister on
`tear_down`. RenderSystem maintains a z-sorted paint list and calls
`paint_context(surface)` on each registered context every frame.

GameMode and Engine never touch the surface. This decoupling means:
- GameMode can be switched without RenderSystem knowing
- Z-ordering is globally correct regardless of entity registration order
- Future rendering systems (sprites, particles) follow the same registration pattern

### Why WidgetContext, not Widget-as-Entity?

Widgets and Entities represent two hierarchies with different concerns. Entities
form a lifecycle tree: set_up, update, tear_down cascade top-down. Widgets form a visual
tree: draw calls cascade through Containers, z-ordering is local, and event routing is
input-driven.

WidgetContext bridges them cleanly. It is an Entity (lifecycle, update) that owns
a Widget subtree (visual, draw). Each WidgetContext is a stacking context: RenderSystem
manages their global z-order; each context manages its own internal z-order through
Container.

### Why Scaffold?

Scaffold formalizes the bootstrapping step. It's temporary — created in `main.py`,
used once, and discarded. The sealed `build()` with ordered hooks guarantees systems
exist before the game mode tries to use them.

---

## Future Improvements

See `suggestions.md` for a tracked list of known improvements.
