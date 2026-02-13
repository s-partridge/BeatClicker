# BeatClicker Game Engine Architecture

## Executive Summary

This document describes a **full architectural conversion** of BeatClicker from a monolithic
Game class into a proper game engine structure. The current codebase has all logic crammed
into `game.py` (~500+ lines) with inconsistent patterns across UI components. This refactor
separates concerns into distinct layers: Application, Services, Controllers, State, Components,
and Static Data.

**Goal**: Game.py becomes a thin shell (~100-150 lines) that only owns the PyGame window,
runs the main loop, and delegates everything else to specialized subsystems.

---

## Architecture Overview

```
                            ┌─────────────────────────────────────────┐
                            │           Game (Application Shell)       │
                            │  - Owns PyGame window/clock              │
                            │  - Runs main loop                        │
                            │  - Delegates input to PlayerController   │
                            │  - Coordinates initialization/shutdown   │
                            └────────────────────┬────────────────────┘
                                                 │
          ┌──────────────────────────────────────┼──────────────────────────────────────┐
          │                                      │                                      │
          ▼                                      ▼                                      ▼
┌─────────────────────┐              ┌─────────────────────┐              ┌─────────────────────┐
│      Services       │              │     Controllers     │              │    Static Data      │
│  (Stateless/Lazy)   │              │                     │              │                     │
├─────────────────────┤              ├─────────────────────┤              ├─────────────────────┤
│ AudioService        │              │ PlayerController    │              │ Catalog             │
│ FileService         │              │  - handle_beat_click│              │  (Instruments)      │
└─────────────────────┘              │  - handle_purchase  │              └─────────────────────┘
                                     └──────────┬──────────┘
                                                │
                    ┌───────────────────────────┴───────────────────────────┐
                    │                                                       │
                    ▼                                                       ▼
          ┌─────────────────────┐                              ┌─────────────────────┐
          │       State         │                              │    Components       │
          │    (Pure Data)      │                              │ (Lifecycle-Managed) │
          ├─────────────────────┤                              ├─────────────────────┤
          │ PlayerState         │◄────── reads/writes ────────►│ ComponentManager    │
          │  - notes            │                              │  - register()       │
          │  - inventory        │                              │  - update_all(dt)   │
          │  - calibration      │                              │  - render_all()     │
          ├─────────────────────┤                              │  - handle_event()   │
          │ SessionState        │                              └──────────┬──────────┘
          │  - chain_tracker    │                                         │
          └─────────────────────┘                              ┌──────────┴──────────┐
                                                               │                     │
                                                               ▼                     ▼
                                                    ┌─────────────────┐   ┌─────────────────┐
                                                    │  MusicSystem    │   │  UI Components  │
                                                    │  (non-visual)   │   │  (visual)       │
                                                    │  needs_render=  │   │  needs_render=  │
                                                    │  False          │   │  True           │
                                                    └─────────────────┘   └─────────────────┘
```

---

## Layer Definitions

### 1. Application Shell (Game)

The Game class becomes a thin orchestrator:
- Owns PyGame window and clock
- Runs main loop: `handle_events() → update(dt) → render()`
- Routes input events to ComponentManager
- Calls MusicSystem.update(dt) explicitly each frame
- Coordinates initialization and shutdown sequence

**Game does NOT know**:
- What a click "means" (that's PlayerController)
- How to calculate costs or income (that's PlayerState + Catalog)
- What notes to play (that's MusicSystem + AudioService)

### 2. Services (Stateless Helpers)

Services are instantiated once and called when needed. They don't participate in the
per-frame lifecycle - no update() calls. Services live in `engine/services/` because
they're reusable infrastructure.

| Service | Responsibility |
|---------|----------------|
| **AudioService** | FluidSynth wrapper. Play notes, manage active note lifetimes, load soundfonts. Has update(dt) only for note expiration. |
| **FileService** | Save/load PlayerState to disk. JSON serialization. Replaces SaveManager. |

### 3. Controllers

Controllers interpret input and update state. They know the game rules.

**PlayerController**:
- `handle_beat_click()` → evaluate timing via MusicSystem, update chain via SessionState, award notes via PlayerState
- `handle_purchase(instrument_id)` → check affordability, deduct notes, add to inventory
- `handle_beat_resolve(had_success, had_wrong)` → award idle income, update chain

**Key insight**: Game routes events to PlayerController. PlayerController knows what
"perfect timing" means (3x multiplier) and how chains work. Game doesn't.

### 4. State (Pure Data)

State classes hold data. They may have helper functions but minimal logic.

| State | Persistence | Contents |
|-------|-------------|----------|
| **PlayerState** | Saved to disk | notes, inventory (Dict[str, int]), calibration_offset |
| **SessionState** | Runtime only | chain_tracker (resets each launch) |

### 5. Components (Lifecycle-Managed)

Components register with ComponentManager for standardized lifecycle:

```python
class Component(ABC):
    z_index: int        # Render ordering (higher = on top)
    visible: bool       # Skip draw() if False
    enabled: bool       # Skip handle_event() if False

    def handle_event(self, event) -> bool:  # Return True if consumed
    def update(self, dt) -> None:
    def draw(self) -> None:
    def shutdown(self) -> None:
```

**Two categories of components**:

1. **MusicSystem** (non-visual)
   - Contains BeatTracker and PatternManager
   - Registered with `needs_render=False`
   - Game calls `music_system.update(dt)` explicitly
   - Lives in `core/music_system.py`

2. **UI Components** (visual)
   - All the visual elements: TempoBar, BeatIcon, StorePanel, etc.
   - Registered with `needs_render=True`
   - ComponentManager handles their lifecycle

### 6. Static Data

**Catalog**: Dict[str, Instrument] loaded once at startup from `config/instruments.json`.
Immutable reference data for instrument definitions (costs, MIDI config, etc.).

---

## Component Hierarchy

### Base Classes

```
Component (ABC)
├── Container           # Owns children, auto-delegates lifecycle
│   ├── StorePanel
│   ├── MenuTab
│   └── CalibrationPanel
└── ReadOnlyView        # Display-only, no-op handle_event/update
    ├── CurrencyDisplay
    └── ChainDisplay
```

### Container Behavior
- Maintains `_children: List[Component]`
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
Game.run()
    │
    ├── _handle_events()
    │       │
    │       ├── QUIT/ESC → Game.running = False
    │       │
    │       └── Other events → component_manager.handle_event(event)
    │                               │
    │                               └── Reverse z-order traversal
    │                                   First component returning True wins
    │
    ├── _update(dt)
    │       │
    │       ├── music_system.update(dt)         # Explicit, not via manager
    │       │       │
    │       │       └── BeatTracker advances timing
    │       │           If beat resolves → callback to Game._on_beat_resolve()
    │       │               → PlayerController.handle_beat_resolve()
    │       │               → AudioService plays sounds
    │       │
    │       ├── audio_service.update(dt)        # Note expiration
    │       │
    │       └── component_manager.update_all(dt)
    │               │
    │               └── Each registered component.update(dt)
    │
    └── _render()
            │
            ├── screen.fill(background)
            │
            └── component_manager.render_all()
                    │
                    └── Components drawn in z-order (low to high)
```

---

## Dependency Injection Strategy

### Rules

1. **Prefer object references over callbacks for data access**
   ```python
   # BAD: 6 callbacks
   def __init__(self, get_bpm, set_bpm, get_offset, set_offset, ...):

   # GOOD: Object references
   def __init__(self, music_system: MusicSystem, player_state: PlayerState):
       self.music_system = music_system
       # Access directly: self.music_system.bpm
   ```

2. **Use callbacks for actions that cross boundaries**
   ```python
   on_click: Callable[[], None]           # User action → controller
   on_purchase: Callable[[str], None]     # Component → controller
   ```

3. **Display components receive state objects**
   ```python
   class ChainDisplay(ReadOnlyView):
       def __init__(self, session_state: SessionState):
           self.session_state = session_state

       def draw(self):
           chain = self.session_state.chain_tracker.get_chain()
   ```

### Current Inconsistencies to Fix

| Component | Current | Target |
|-----------|---------|--------|
| CalibrationPanel | 6 getter/setter callbacks | music_system + player_state refs |
| TempoBar | 5 getter callbacks | music_system ref |
| ChainDisplay | 2 getter callbacks | session_state ref |

---

## File Organization

```
src/beatclicker/
├── main.py                           # Entry point
├── game.py                           # Thin application shell (~150 lines)
│
├── engine/                           # REUSABLE ENGINE INFRASTRUCTURE
│   ├── __init__.py
│   ├── component.py                  # Component ABC (lifecycle interface)
│   ├── container.py                  # Container base class
│   ├── readonly_view.py              # ReadOnlyView base class
│   ├── component_manager.py          # Lifecycle management
│   └── services/
│       ├── __init__.py
│       ├── audio_service.py          # FluidSynth wrapper [MOVED from core/audio_manager.py]
│       └── file_service.py           # JSON save/load [MOVED from core/save_manager.py]
│
├── core/                             # GAME-SPECIFIC LOGIC
│   ├── __init__.py
│   ├── config.py                     # Path constants
│   ├── catalog.py                    # load_catalog() → Dict[str, Instrument]
│   ├── instrument.py                 # Instrument data class
│   ├── player_state.py               # Persistent state (notes, inventory, calibration)
│   ├── session_state.py              # Runtime state (chain_tracker) [NEW]
│   ├── music_system.py               # BeatTracker + PatternManager [RENAMED from music_state.py]
│   ├── beat.py                       # Beat data class
│   ├── beat_tracker.py               # Beat timing logic
│   ├── chain_tracker.py              # Chain/combo logic
│   ├── measure_tracker.py            # Measure/phrase tracking
│   ├── music_theory.py               # Scale, chord helpers
│   └── pattern_manager.py            # Pattern generation
│
├── controllers/                      # GAME-SPECIFIC CONTROLLERS
│   ├── __init__.py
│   └── player_controller.py          # Input interpretation [NEW]
│
└── ui/                               # GAME-SPECIFIC UI (extends engine bases)
    ├── __init__.py
    ├── components.py                 # Label, Panel, Button primitives
    ├── beat_icon.py
    ├── tempo_bar.py
    ├── store_panel.py                # Extends engine.Container
    ├── menu_tab.py                   # Extends engine.Container
    ├── calibration_panel.py          # Extends engine.Container
    ├── currency_display.py           # Extends engine.ReadOnlyView
    └── chain_display.py              # Extends engine.ReadOnlyView
```

### Engine vs Game-Specific

The `engine/` folder contains **reusable infrastructure** that could be copied to another PyGame project:

| Module | Purpose |
|--------|---------|
| `engine/component.py` | Component ABC with z_index, visible, enabled, lifecycle methods |
| `engine/container.py` | Base class for components that own children |
| `engine/readonly_view.py` | Base class for display-only components |
| `engine/component_manager.py` | Registry that calls lifecycle methods in order |
| `engine/services/audio_service.py` | FluidSynth wrapper (reusable for any soundfont-based game) |
| `engine/services/file_service.py` | JSON save/load (reusable for any game with save files) |

Everything else in `core/`, `controllers/`, and `ui/` is BeatClicker-specific.

### File Changes Summary

| Old Location | New Location | Reason |
|--------------|--------------|--------|
| `core/music_state.py` | `core/music_system.py` | It's lifecycle-managed, not pure state |
| `core/audio_manager.py` | `engine/services/audio_service.py` | Reusable engine service |
| `core/save_manager.py` | `engine/services/file_service.py` | Reusable engine service |
| `ui/component.py` | `engine/component.py` | Reusable engine ABC |
| (new) | `engine/container.py` | Reusable engine base class |
| (new) | `engine/readonly_view.py` | Reusable engine base class |
| (new) | `engine/component_manager.py` | Reusable engine infrastructure |
| (new) | `core/session_state.py` | Game-specific runtime state |
| (new) | `controllers/player_controller.py` | Game-specific controller |

---

## Migration Phases

### Phase 1: Engine Infrastructure

Create the reusable engine layer:

1. Create `engine/` directory structure
2. Move `ui/component.py` → `engine/component.py`, enhance with z_index, visible, enabled
3. Create `engine/container.py` - Container base class
4. Create `engine/readonly_view.py` - ReadOnlyView base class
5. Create `engine/component_manager.py` - ComponentManager class
6. Create `engine/services/` directory
7. Move `core/audio_manager.py` → `engine/services/audio_service.py`
8. Move `core/save_manager.py` → `engine/services/file_service.py`
9. Update imports throughout codebase (use aliases temporarily for compatibility)

### Phase 2: Game-Specific Infrastructure

Create game-specific state and controllers:

1. Rename `core/music_state.py` → `core/music_system.py`
2. Create `core/session_state.py` - SessionState wrapping ChainTracker
3. Create `controllers/` directory
4. Create `controllers/player_controller.py` - Extract game logic from Game

### Phase 3: UI Component Migration

Migrate UI components to extend engine bases:

1. Migrate StorePanel to extend engine.Container
2. Migrate MenuTab to extend engine.Container
3. Migrate CalibrationPanel to extend engine.Container
4. Migrate CurrencyDisplay to extend engine.ReadOnlyView
5. Migrate ChainDisplay to extend engine.ReadOnlyView

### Phase 4: Dependency Injection Cleanup

Standardize how components access data:

1. CalibrationPanel: Replace 6 callbacks with music_system + player_state refs
2. TempoBar: Replace callbacks with music_system ref
3. ChainDisplay: Replace callbacks with session_state ref

### Phase 5: Refactor Game

Wire everything together:

1. Move chain_tracker from Game to SessionState
2. Instantiate PlayerController in Game
3. Instantiate ComponentManager in Game
4. Register all components with ComponentManager
5. Replace manual component loops with manager calls
6. Route input events through PlayerController

### Phase 6: Cleanup

1. Remove obsolete wrapper functions from Game
2. Remove old callback patterns
3. Remove temporary import aliases
4. Verify Game is ~100-150 lines
5. Verify engine/ has no imports from core/, controllers/, or ui/

---

## Key Design Decisions

### Why ComponentManager Instead of Full ECS?

ECS (Entity-Component-System) is a pattern where:
- Entities are just IDs
- Components are pure data (Position, Velocity, etc.)
- Systems iterate over entities with specific component combinations

ECS optimizes for **thousands of homogeneous instances** stored contiguously for cache-friendly
iteration. Our UI layer has **~10 heterogeneous singletons** - each component is a unique class
with one instance. ECS is structurally inapplicable here.

ComponentManager is simply a registry that calls lifecycle methods in order. No fancy data layout.

### Why MusicSystem Lives in core/ but is a Component

MusicSystem (BeatTracker + PatternManager) has lifecycle behavior - it needs `update(dt)` called
every frame to advance beat timing. This makes it a Component architecturally.

However, it's NOT a UI component:
- It doesn't render anything (`needs_render=False`)
- It's game logic, not presentation
- Game calls `music_system.update(dt)` explicitly for clarity

It lives in `core/music_system.py` because it's core game logic, but it implements the Component
interface for lifecycle management.

### Why Services Instead of Static Singletons?

- **Testability**: Can mock/replace in tests
- **Explicit dependencies**: Clear what each component needs
- **Lifetime control**: Can shutdown cleanly
- **Not per-frame**: Instantiated once, called when needed

### Why PlayerController?

Separates "what happened" from "what it means":
- Game receives click event, doesn't know what it means
- PlayerController knows: evaluate timing, calculate multiplier, update chain, award notes

Benefits:
- Game is testable without full game logic
- Economy/timing rules live in one place
- Easy to modify gameplay without touching Game

---

## Future: Particle Systems

ComponentManager handles heterogeneous UI singletons. Particle effects (note bursts, sparkles
on perfect hits) would involve **hundreds of homogeneous instances** - the one case where ECS
patterns and data-oriented layout actually apply.

ECS optimizes for thousands of identical data structures (particles with position, velocity,
lifetime) stored contiguously in memory for cache-friendly iteration.

A future ParticleSystem component would:
- Register with ComponentManager as a single component
- Internally store particles in contiguous arrays: positions[], velocities[], lifetimes[]
- Use **NumPy for vectorized update math** (Python loop overhead otherwise kills performance)
- Blit sprites at each position in draw()

PyGame has no native particle system, so this would be custom. The architecture accommodates it:
ComponentManager doesn't care what a component does internally, only that it implements the
lifecycle interface.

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
- [ ] game.py is ~100-150 lines (thin shell only)
- [ ] All game logic lives in PlayerController
- [ ] All state access goes through PlayerState/SessionState
- [ ] UI components extend engine.Container or engine.ReadOnlyView
- [ ] Z-index ordering works correctly
- [ ] No circular dependencies between layers
- [ ] All old manager classes removed or renamed to services
- [ ] engine/ has NO imports from core/, controllers/, or ui/ (reusability check)
