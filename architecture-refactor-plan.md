# BeatClicker Game Engine Architecture

## Executive Summary

This document describes a **full architectural conversion** of BeatClicker from a monolithic
Game class into a proper game engine structure. The current codebase has all logic crammed
into `game.py` (~500+ lines) with inconsistent patterns across UI elements. This refactor
separates concerns into distinct layers: Engine, Systems, Actors, State, Widgets,
and Static Data.

**Goal**: Game.py becomes pure setup (~50-100 lines) that instantiates systems and actors,
registers them with the Engine, and starts the loop. The Engine owns the main loop and all
lifecycle management. The Engine is fully agnostic—it could run a game with a window, a
headless server, or anything else depending on what's registered.

The Engine maintains two registries:
- **Systems**: Infrastructure (WindowSystem, AudioSystem)
- **Actors**: Game entities with behavior (PlayerController, Store, BeatTracker, ChainTracker)

**Diagram**: See `architecture-diagram.mmd` for a visual overview (Mermaid format).

---

## Layer Definitions

### 1. GameInstance

The GameInstance is the game-specific configuration layer, owned by the Engine.
It persists for the lifetime of the application and is responsible for registering systems,
actors, and the UI root widget.

```python
class GameInstance(ABC):
    _actor_id : int
    actor_name : str
    def load(self, engine: "Engine") -> None   # Called by Engine.set_up() after systems initialize
    def tear_down(self) -> None                # Called by Engine.tear_down()
```

Engine owns one GameInstance. `load()` is called during `engine.set_up()` after all systems
have been initialized. Subclasses register remaining systems, create and register actors,
load state, and set the UI root widget.

**GameInstance does NOT**:
- Own the window (that's WindowSystem)
- Run the main loop (that's Engine)
- Know what a click "means" (that's PlayerController)
- Know how to calculate costs or income (that's Store)

**BCGameInstance** (`core/bc_game_instance.py`) is the BeatClicker concrete subclass.
`main.py` passes it to the Engine before calling `run()`:

```python
# main.py
engine.load(BCGameInstance())
engine.run()
```

### 2. Engine

The Engine is reusable infrastructure that runs any game:
- Maintains two registries: Systems (infrastructure) and Actors (game entities), both keyed by ID
- Owns the Chrono timing system for delta time measurement
- Runs the main loop: `handle_events() → update(dt) → render()`
- Calls lifecycle hooks on systems and actors that implement them
- Fully agnostic—makes no assumptions about what's registered
- All timing uses **float seconds** (dt parameter in update() is always seconds)

```python
class Engine:
    _systems: dict[int, System]             # Registry keyed by system_id
    _actors: dict[int, Actor]               # Registry keyed by actor_id
    chrono: Chrono                          # Timing system (created in __init__)
    def load_game_instance(self, instance: GameInstance) -> None
    def register_system(self, system: System) -> None
    def register_actor(self, actor: Actor) -> None
    def set_up(self) -> None               # Initialize all subscribed systems
    def get_system_by_id(self, system_id: int) -> System
    def get_actor_by_id(self, actor_id: int) -> Actor
    def get_system_by_name(self, name: str) -> System
    def get_actor_by_name(self, name: str) -> Actor
    def get_systems_by_type(self, system_type: type) -> list[System]
    def get_actors_by_type(self, actor_type: type) -> list[Actor]
    def run(self) -> None      # Calls set_up(), then runs main loop
    def tear_down(self) -> None            # Tear down actors and systems
```

Any game should only ever have one Engine. The single engine should be module-accessible, instantiated the first time the module is loaded.

### 3. Systems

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
    def render(self) -> None:       # Called each frame (optional)
    def handle_event(self, event) -> bool:  # Return True if consumed (optional)
    def tear_down(self) -> None:     # Release resources (optional)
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
| **WindowSystem** | `engine/systems/` | PyGame window, widget tree management, rendering |
| **AudioSystem** | `engine/systems/` | FluidSynth wrapper, note playback, soundfonts |

#### WindowSystem API

```python
class WindowSystem(System):
    def __init__(self, width: int, height: int, title: str):
        ...

    def get_hooks(self) -> list[str]:
        return ["set_up", "update", "render", "handle_event", "tear_down"]

    def set_root(self, widget: Widget) -> None:
        # Game passes in its root widget/frame

    def set_up(self) -> None:
        # Initialize pygame display

    def update(self, dt: float) -> None:
        # Update widget tree

    def render(self) -> None:
        # Clear screen, draw widget tree in z-order, flip display

    def handle_event(self, event) -> bool:
        # Distribute events to widget tree

    def tear_down(self) -> None:
        # Cleanup pygame display
```

Game creates a root widget (game-specific layout) and passes it to WindowSystem via
`set_root()`. WindowSystem manages the window and renders whatever widget tree it receives.

### 4. Actors

Actors are game entities with behavior—the "people" in the game world. Each actor has
responsibilities and makes decisions within its domain. Actors register with the Engine
and receive lifecycle hooks.

```python
class Actor(ABC):
    _actor_id : int                # Unique actor identifier, set on creation
    actor_name : str               # Name for an actor, not unique, editable
    initialized : bool             # Set to True when set_up() runs
    _components : list[Component]  # Components owned by this actor
    def add_component(self, component: Component) -> None
    def set_up(self) -> None:      # Sealed. Sets initialized=True, calls _on_set_up()
    def _on_set_up(self) -> None:  # Override in subclasses instead of set_up()
    def update(self, dt: float) -> None:  # dt in seconds (optional)
    def tear_down(self) -> None:   # Sealed. Calls _on_tear_down(), then tears down components
    def _on_tear_down(self) -> None:  # Override in subclasses instead of tear_down()
```

**Template Method pattern**: `set_up()` and `tear_down()` are sealed on the base class.
Subclasses override `_on_set_up()` and `_on_tear_down()` instead. This eliminates
`super().set_up()` calls and guarantees that base-class bookkeeping (e.g. setting
`initialized`) always runs.

| Actor | Location | Responsibility |
|-------|----------|----------------|
| **PlayerController** | `core/` | Handles user input, coordinates with other actors |
| **Store** | `core/` | Pricing logic, transactions |
| **MusicController** | `core/` | Beat tracking, pattern generation (contains BeatTracker, PatternManager internally) |
| **ChainTracker** | `core/` | Combo tracking, multipliers |

**Key insight**: Actors are MVC Controllers. They contain the game logic. The Store knows
pricing rules. The BeatTracker knows timing rules. PlayerController routes user input
to the appropriate actors.

### 5. State (Pure Data)

State classes hold data. They may have helper functions but minimal logic.

| State | Persistence | Contents |
|-------|-------------|----------|
| **PlayerState** | Saved to disk | notes, inventory (Dict[str, int]), calibration_offset |
| **SessionState** | Runtime only | chain_tracker (resets each launch) |

### 6. Widgets (UI Elements)

Widgets are visual UI elements managed by WindowSystem. They are NOT Systems—they're a
separate hierarchy for building user interfaces.

```python
class Widget(ABC):
    z_index: int                   # Render ordering (higher = on top)
    visible: bool                  # Skip draw() if False
    enabled: bool                  # Skip handle_event() if False
    _components: list[Component]   # Components owned by this widget

    def add_component(self, component: Component) -> None
    def handle_event(self, event) -> bool:  # Return True if consumed
    def update(self, dt: float) -> None:
    def draw(self, surface) -> None:
    def tear_down(self) -> None:   # Tears down components, then self
```

### 7. Static Data

**Catalog**: Dict[str, Instrument] loaded once at startup from `config/instruments.json`.
Immutable reference data for instrument definitions (costs, MIDI config, etc.).

---

## Widget Hierarchy

### Base Classes (engine/widgets/)

```
Widget (ABC)
├── Container (ABC)           # Owns children, auto-delegates lifecycle
│   └── Panel                 # Concrete (ui/widgets.py)
│       ├── StorePanel
│       ├── MenuTab
│       └── CalibrationPanel
├── ReadOnlyView (ABC)        # Display-only, no-op handle_event/update
│   └── Label                 # Concrete (ui/widgets.py)
│       ├── CurrencyDisplay
│       └── ChainDisplay
└── Button                    # Concrete clickable widget (ui/widgets.py)
```

### Container Behavior
- Maintains `_children: List[Widget]`
- `handle_event()`: Routes to children in reverse z-order (top first), stops on first consumer
- `update(dt)`: Calls update on all children
- `draw()`: Draws children in z-order (bottom first)
- `shutdown()`: Shuts down all children

### ReadOnlyView Behavior
- `handle_event()`: Always returns False (never consumes)
- `update(dt)`: No-op by default (override for animations)
- Only implements `draw()`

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
    ├── engine.load(BCGameInstance())
    │       │
    │       └── Engine stores GameInstance; does not call load() yet
    │
    └── engine.run()
            │
            ▼
Engine.run()
    │
    ├── Engine.set_up()
    │       │
    │       ├── For each subscribed system (in registration order):
    │       │       ├── Chrono.set_up() → Initialize pygame.Clock
    │       │       ├── WindowSystem.set_up() → Initialize pygame display
    │       │       └── BCAudioSystem.set_up() → Initialize FluidSynth, register instruments
    │       │
    │       └── game_instance.load(engine)
    │               │
    │               └── BCGameInstance.load():
    │                       ├── Load catalog, PlayerState, SaveManager
    │                       ├── Create and register actors (deferred set_up)
    │                       └── Build UI widget tree, call window_system.set_root()
    │
    ├── For each uninitialized actor:
    │       └── actor.set_up() → actor._on_set_up() (systems now available)
    │
    ▼
    [MAIN LOOP]
    │
    ├── dt = chrono.tick(60) → Returns float seconds
    │
    ├── _handle_events()
    │       │
    │       ├── QUIT → Engine.running = False
    │       │
    │       └── For each system/actor with handle_event():
    │               └── First returning True wins
    │
    ├── _update(dt)  [dt in seconds]
    │       │
    │       ├── For each subscribed system:
    │       │       ├── WindowSystem.update(dt) → Updates widget tree
    │       │       └── AudioSystem.update(dt) → Note expiration
    │       │
    │       └── For each actor:
    │               ├── MusicController.update(dt) → Advances timing, manages patterns
    │               └── ChainTracker.update(dt) → Updates combo state
    │
    └── _render()
            │
            └── For each subscribed system:
                    └── WindowSystem.render() → Clear, draw widgets, flip
```

---

## Components

### Overview

Components are reusable pieces of functionality that attach to other objects (actors,
widgets, etc.). They follow composition over inheritance—an actor "has a" Broadcaster,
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

All components inherit from Component. The Actor and Widget base classes manage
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

This solves the dangling reference problem: widgets don't hold references to actors,
they subscribe to event channels. When an actor dies, widgets simply stop receiving
events.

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
- `publish()` calls each listener with `**kwargs`, silently does nothing if no listeners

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
| `actor_removed` | `actor_id` | Engine | Any interested widgets |

### Service Access

Systems can hold references to other systems directly. Systems always exist for
the lifetime of the engine, so dangling references aren't a concern. Actors look
up systems via engine getter functions:

```python
class MusicController(Actor):
    def _on_set_up(self) -> None:
        self.audio = engine.get_system_by_name("BCAudioSystem")
        self.broadcaster = Broadcaster(engine.event_dispatcher)
        self.add_component(self.broadcaster)
```

---

## File Organization

```
src/beatclicker/
├── main.py                           # Entry point: engine.load(BCGameInstance()); engine.run()
│
├── engine/                           # REUSABLE ENGINE INFRASTRUCTURE
│   ├── __init__.py
│   ├── engine.py                     # Engine class - systems + actors, runs loop
│   ├── system.py                     # System ABC - infrastructure lifecycle
│   ├── actor.py                      # Actor ABC - game entity lifecycle
│   ├── game_instance.py              # GameInstance ABC - owned by Engine
│   ├── component.py                  # Component ABC - composable functionality [NEW]
│   ├── widget.py                     # Widget ABC - UI elements
│   ├── container.py                  # Widget subtype - owns children
│   ├── readonly_view.py              # Widget subtype - display only
│   ├── components/
│   │   ├── __init__.py
│   │   ├── broadcaster.py            # Publishes events [NEW]
│   │   └── listener.py               # Subscribes to events [NEW]
│   └── systems/
│       ├── __init__.py
│       ├── chrono.py                 # Timing system [NEW]
│       ├── event_dispatcher.py       # Pub/sub event system [NEW]
│       ├── window_system.py          # PyGame window management [NEW]
│       └── audio_system.py           # FluidSynth wrapper [MOVED from core/audio_manager.py]
│
├── core/                             # GAME-SPECIFIC: ACTORS + STATE + DATA
│   ├── __init__.py
│   ├── config.py                     # Path constants
│   │
│   │   # Actors (game entities with behavior)
│   ├── bc_game_instance.py           # GameInstance: BeatClicker-specific load/tear_down
│   ├── bc_audio_system.py            # AudioSystem: loads soundfont + catalog instruments
│   ├── player_controller.py          # Actor: handles user input [NEW]
│   ├── store.py                      # Actor: pricing, transactions [NEW]
│   ├── music_controller.py           # Actor: beat/pattern coordination [RENAMED from music_state.py]
│   ├── chain_tracker.py              # Actor: chain/combo logic
│   │
│   │   # Internal to MusicController
│   ├── beat_tracker.py               # Beat timing logic
│   ├── pattern_manager.py            # Pattern generation
│   │
│   │   # State (pure data)
│   ├── player_state.py               # Data: notes, inventory, calibration
│   ├── session_state.py              # Data: runtime state [NEW]
│   │
│   │   # Supporting modules
│   ├── catalog.py                    # load_catalog() → Dict[str, Instrument]
│   ├── instrument.py                 # Instrument data class
│   ├── beat.py                       # Beat data class
│   ├── measure_tracker.py            # Measure/phrase tracking
│   └── music_theory.py               # Scale, chord helpers
│
└── ui/                               # GAME-SPECIFIC WIDGETS (View layer)
    ├── __init__.py
    ├── components.py                 # Backward compat, re-exports from engine.widgets
    ├── beat_icon.py
    ├── tempo_bar.py
    ├── store_panel.py                # Extends engine.Container
    ├── menu_tab.py                   # Extends engine.Container
    ├── calibration_panel.py          # Extends engine.Container
    ├── currency_display.py           # Extends engine.ReadOnlyView
    └── chain_display.py              # Extends engine.ReadOnlyView
```

### Engine vs Game-Specific

The `engine/` folder contains **reusable infrastructure** that could be used for any game:

| Module | Purpose |
|--------|---------|
| `engine/engine.py` | Engine class - systems + actors registries, runs main loop, owns Chrono |
| `engine/system.py` | System ABC - infrastructure lifecycle hooks |
| `engine/actor.py` | Actor ABC - game entity lifecycle hooks |
| `engine/component.py` | Component ABC - composable functionality base |
| `engine/components/broadcaster.py` | Publishes events to channels |
| `engine/components/listener.py` | Subscribes to channels, tracks subscriptions |
| `engine/widgets/widget.py` | Widget ABC - UI element base with z_index, visible, enabled |
| `engine/widgets/container.py` | Widget subtype for widgets that own children |
| `engine/widgets/readonly_view.py` | Widget subtype for display-only widgets |
| `engine/systems/chrono.py` | Timing system - delta time, frame limiting (abstracts pygame.Clock) |
| `engine/systems/window_system.py` | PyGame window, widget tree, rendering |
| `engine/systems/audio_system.py` | FluidSynth wrapper (reusable for soundfont-based games) |

Everything in `core/` and `ui/` is BeatClicker-specific.

### File Changes Summary

| Old Location | New Location | Reason |
|--------------|--------------|--------|
| `core/audio_manager.py` | `engine/systems/audio_system.py` | Reusable engine system |
| `core/save_manager.py` | (stays in core/) | Game-specific, uses PlayerState |
| `core/music_state.py` | `core/music_controller.py` | It's an Actor, not pure state |
| `ui/components.py` | `engine/widgets/widgets.py` | Primitives moved to engine |
| (new) | `engine/engine.py` | Core engine class |
| (new) | `engine/system.py` | System ABC |
| (new) | `engine/actor.py` | Actor ABC |
| (new) | `engine/component.py` | Component ABC |
| (new) | `engine/components/broadcaster.py` | Event publisher component |
| (new) | `engine/components/listener.py` | Event subscriber component |
| (new) | `engine/systems/chrono.py` | Timing system |
| (new) | `engine/systems/event_dispatcher.py` | Pub/sub event system |
| (new) | `engine/widgets/widget.py` | Widget ABC |
| (new) | `engine/widgets/container.py` | Widget subtype |
| (new) | `engine/widgets/readonly_view.py` | Widget subtype |
| (new) | `engine/systems/window_system.py` | PyGame window management |
| (new) | `core/player_controller.py` | Actor: handles user input |
| (new) | `core/store.py` | Actor: pricing, transactions |
| (new) | `core/session_state.py` | Runtime state data |

---

## Migration Phases

### Phase 1: Engine Core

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

### Phase 2: Widget Infrastructure

Create the widget hierarchy:

1. Create `engine/widgets/` subfolder
2. Create `engine/widgets/widget.py` - Widget ABC with z_index, visible, enabled
3. Create `engine/widgets/container.py` - Container base class (Widget subtype)
4. Create `engine/widgets/readonly_view.py` - ReadOnlyView base class (Widget subtype)
5. Migrate `ui/components.py` → `engine/widgets/widgets.py` (Label, Panel, Button)

Note: WindowSystem handles widget tree management directly via set_root(). No
separate UISystem is needed.

### Phase 3: Actors

Create game entity actors:

1. Create `core/player_controller.py` - Actor: handles user input
2. Create `core/store.py` - Actor: pricing, transactions
3. Rename `core/music_state.py` → `core/music_controller.py`, convert to Actor
4. Convert `core/chain_tracker.py` to Actor
5. Create `core/session_state.py` - Runtime state data

### Phase 4: Widget Migration

Migrate UI widgets to extend concrete base classes:

1. Migrate StorePanel to extend Panel
2. Migrate MenuTab to extend Panel
3. Migrate CalibrationPanel to extend Panel
4. Migrate CurrencyDisplay to extend Label
5. Migrate ChainDisplay to extend Label

### Phase 5: Event Integration

Wire up event-based communication for **state change broadcasts only**. UI action callbacks
(button clicks) remain as direct function calls until Phase 6 when actors take over.

**State Change Events** (one-to-many broadcasts):

1. `notes_changed` - Published when PlayerState currency changes
   - Add Broadcaster to Game (temporary - will move to PlayerState in Phase 6)
   - Add Listener to CurrencyDisplay and StorePanel
   - CurrencyDisplay stops polling player_state.notes in update()
   - StorePanel refreshes affordability on notes changes

2. `chain_changed` - Published when ChainTracker combo changes
   - Add Broadcaster to ChainTracker
   - Add Listener to ChainDisplay
   - ChainDisplay stops polling via get_chain/get_multiplier callbacks
   - Remove callback parameters from ChainDisplay constructor

3. `inventory_changed` - Published when instruments are purchased
   - Published by Game after purchase completes (temporary)
   - StorePanel subscribes to refresh display

4. `beat_resolved` - Convert MusicController callback to event
   - Replace register_resolve_listener callback pattern with event publish
   - Game subscribes to handle beat resolution logic

**Keep as Direct Callbacks** (not events):
- BeatIcon on_click → Game (button action, not state broadcast)
- StorePanel on_purchase → Game (button action, not state broadcast)
- MenuTab on_save/on_load → Game (button actions)
- CalibrationPanel getters/setters → MusicController/TempoBar (utility functions)

**Why Not Button Events**: Button clicks are commands (do this action), not state changes
(something changed). They route to a single handler, not broadcast to multiple subscribers.
Phase 6 will refactor where these callbacks route to (PlayerController, Store actors) but
they'll remain direct function calls.

### Phase 6: Refactor Game

Convert Game to pure setup:

1. Game creates Engine instance
2. Game creates and registers all systems with Engine
3. Game creates and registers all actors with Engine
4. Game calls engine.run() - Engine owns the main loop
5. Remove main loop from Game entirely

### Phase 7: Cleanup

1. Remove obsolete wrapper functions from Game
2. Remove old callback patterns
3. Remove temporary import aliases
4. Verify Game is ~50-100 lines (setup only)
5. Verify engine/ has no imports from core/ or ui/

### Phase 8: GameInstance

1. Create `engine/game_instance.py` — GameInstance ABC with `load(engine)` and `tear_down()` hooks
2. Add `engine.load(instance)` to Engine; call `instance.load(self)` in `set_up()` after systems initialize
3. Create `core/bc_game_instance.py` — BCGameInstance absorbs everything currently in `game.py`:
   system registration (WindowSystem, BCAudioSystem), state loading (Catalog, PlayerState,
   SaveManager), actor creation and registration, UI widget tree construction, save-on-exit
4. Simplify `main.py` to `engine.load(BCGameInstance()); engine.run()`
5. Delete `game.py`

### Phase 9: Lifecycle Template Method Pattern

1. Seal `set_up()` and `tear_down()` on `Actor`; add `_on_set_up()` and `_on_tear_down()` hooks
2. Same pattern on `System` for all hooks (`_on_set_up`, `_on_update`, `_on_render`, `_on_handle_event`, `_on_tear_down`)
3. Same pattern on `Widget` for all hooks
4. Rename all `set_up()` overrides in actors, systems, and widgets to `_on_set_up()`; remove `super()` calls
5. Fix `immediate` logic inversion in `Engine.register_actor()` (currently `if not immediate` should be `if immediate`)

---

## Key Design Decisions

### Why Engine + Systems Instead of Monolithic Game?

The original Game class did everything: owned the window, ran the loop, managed UI, handled
input, tracked state. This led to a 500+ line monolith that was hard to test, modify, or reuse.

The Engine pattern separates concerns:
- **Engine**: Reusable loop runner and system container
- **Systems**: Self-contained units of functionality
- **Game**: Just configuration/setup

Benefits:
- Engine is reusable across projects
- Systems are testable in isolation
- Adding features means adding systems, not modifying Game
- Engine is agnostic—could run a windowed game, headless server, or anything else

### Why Two Registries (Systems + Actors)?

**Systems** are infrastructure—reusable across games:
- WindowSystem, AudioSystem
- Handle low-level concerns (display, sound)

**Actors** are game entities—specific to this game:
- PlayerController, Store, BeatTracker, ChainTracker
- Handle game logic (input, pricing, timing, combos)

This separation keeps the engine reusable. A different game would use the same Systems
but register different Actors.

### Why Actors?

Actors are the MVC Controllers—entities with responsibilities. Each actor handles its
domain:
- **Store**: Knows pricing rules, handles transactions
- **BeatTracker**: Knows timing rules, evaluates beats
- **ChainTracker**: Knows combo rules, tracks multipliers
- **PlayerController**: Routes user input to other actors

This is classic OOP: objects with behavior, not just data structures with external
functions operating on them.

### Why Widgets Are Separate?

Widgets are the MVC View—they display and accept input, but don't make decisions.
WindowSystem manages widget lifecycle via set_root(). Widgets talk to Actors via callbacks.

The separation:
- **Actors**: Controllers (logic)
- **State**: Model (data)
- **Widgets**: View (presentation)

---

## Future Improvements

### MenuTab Modal Conversion

**Current Implementation**: MenuTab's "dropdown" menu is not a true dropdown or child widget.
It's an overlay that renders in the center of the screen, conditionally drawn when `menu_open`
is True. The panel and buttons are not added as children to MenuTab; they're just stored as
instance variables and rendered manually in `draw()`.

**Future Work**: Convert MenuTab's overlay to a proper modal dialog pattern:
- Create a Modal widget that extends Container
- Modals should be rendered at Z_MODAL level (z_index=100)
- Modal should handle backdrop clicks to close
- MenuTab should create/destroy or show/hide the modal instead of toggling a flag
- This aligns with proper UI architecture where all widgets are part of the widget tree

**Why Not Now**: The current overlay behavior works and changing it during Phase 4 would
expand scope. Better to complete the widget migration first and address modal patterns
as a post-Phase 7 enhancement.

### Particle Systems

The Engine/System architecture handles heterogeneous major systems. Particle effects (note
bursts, sparkles on perfect hits) would involve **hundreds of homogeneous instances** - a
different problem that benefits from ECS (Entity-Component-System) and data-oriented design.

A future ParticleSystem would:
- Register with Engine as a single System
- Internally store particles in contiguous arrays: positions[], velocities[], lifetimes[]
- Use **NumPy for vectorized update math** (Python loop overhead otherwise kills performance)
- Blit sprites at each position in render()

PyGame has no native particle system, so this would be custom. The architecture accommodates it:
Engine doesn't care what a System does internally, only that it implements lifecycle hooks.

An AnimationSystem could follow similar patterns for sprite animations.

### UI Action Routing After Phase 6

Currently (Phase 5), UI button callbacks route directly to Game functions. In Phase 6 when
Game becomes pure setup, these need to route to appropriate actors:

- **BeatIcon on_click** → PlayerController.handle_click()
  - PlayerController evaluates click via MusicController
  - PlayerController coordinates with ChainTracker for combo updates
  - PlayerController awards notes to PlayerState

- **StorePanel on_purchase** → Store.purchase(instrument_id)
  - Store validates affordability and executes transaction
  - Store publishes inventory_changed event after successful purchase

The callbacks remain direct function calls (not events), but their destination changes from
Game to the appropriate actor. This requires WindowSystem integration so widgets can look up
actors via the engine when needed, or Game passes actor references to widgets at construction.

### PlayerState Event Publishing

Phase 5 has Game publishing `notes_changed` after modifying PlayerState. This is temporary
because PlayerState is currently a pure data class without engine access.

**Post-Phase 7 Options**:

1. **Observer Pattern in PlayerState**: Add internal observer list to PlayerState, publish
   locally without engine dependency. Game or actors register callbacks during setup.

2. **PlayerState as Component**: Convert PlayerState to a Component owned by an actor (e.g.,
   PlayerController). The actor publishes events when state changes.

3. **Explicit Event Publishing**: Keep PlayerState pure data, but callers explicitly publish
   events after mutations (current approach, formalized).

Option 1 maintains PlayerState independence. Option 2 fits the component architecture.
Option 3 is simplest but requires discipline (easy to forget event publish).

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
- [ ] game.py is deleted; BCGameInstance in core/ owns all setup
- [ ] main.py is `engine.load(BCGameInstance()); engine.run()`
- [ ] Engine is a module-accessible singleton
- [ ] Engine owns and runs the main loop
- [ ] Engine has two registries: systems and actors
- [ ] Game logic lives in Actors (Store, MusicController, ChainTracker, PlayerController)
- [ ] State is pure data (PlayerState, SessionState)
- [ ] Game widgets extend Panel, Label, or Button (concrete implementations)
- [ ] Z-index ordering works correctly for widgets
- [ ] No circular dependencies between layers
- [ ] All old manager classes converted to systems
- [ ] engine/ has NO imports from core/ or ui/ (reusability check)
- [ ] Engine is fully agnostic (no game-specific code)
