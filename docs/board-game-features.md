# Board Game Engine Features

Design for the engine features needed to build turn-based board games on the BeatClicker engine. Space Game is the first consumer. Work happens on the `board-game-features` branch.

Status: draft.

## Scope

A feature belongs in the engine if a different game could use it unchanged. Hex math, cameras, controllers, turn sequencing, random streams, and the hex map format meet that test. Game rules and content (planets, resources, combat) stay in the game.

Constitution (the partial C++ port) shows where the engine design is heading. Where the two disagree, Constitution is newer and more refined, and its approach is the one to follow. This design follows its direction so that ideas carry over between the two:

- Lifecycle hooks call their parent's hook (`super()` in Python), so every ancestor's hook runs. Sealed entry points protect only the root's own work.
- Components should not depend on their owner's concrete type.
- Gameplay should read input actions, not keys.
- A controller and what it controls should be separate objects linked by a reference.
- Systems should own their data.
- Function names show ownership: `add...` takes ownership, `remove...` gives it back, `destroy...` ends the object, and `make...` returns a new object to the caller.

One more principle applies to everything drawn: **positions are in world units, not pixels.** Only the camera converts world units to screen pixels. This lets anything on screen scale, including shapes, sprites, and vector images.

### Coordinate Spaces

| Space | Convention | Why |
|---|---|---|
| Grid (maps, hex grids) | Row 0 at the top, rows increase downward | Reading order: a row number is a position in a sequence, as in a file or spreadsheet |
| World | x right, y up, positive rotation counterclockwise | A higher position has a higher value; matches the math convention and Constitution's world |
| Screen | Pixel (0, 0) at the top left, y increases downward | How displays and image memory are laid out |

`HexLayout` converts grid to world, and the camera converts world to screen. Each negates y, so a grid appears on screen exactly as it is stored. No code between the grid and the camera works in y-down world coordinates.

## Current State

| Feature | State |
|---|---|
| Hex math (`engine/hex/`) | Done: axial coordinates, offset conversion, layout, radius and ring queries |
| Components | Done: lifecycle state and update hook; no owner reference, by design |
| Transforms, cameras | Done: `TransformComponent`, `SceneEntity`, `CameraComponent`, `CameraEntity` |
| Drawing | Done: `RenderSystem` draws the scene through the camera, then the UI |
| Map loading | Done: `engine/hexmap/` reads, validates, and builds hex map files |
| Input | Done: `UISystem` gets input first, then `InputSystem` maps it to named actions |
| Controllers | Done: `Controller`, `CameraController`, `QuitController`, `VisibilityController` |
| Turn sequencing | Done: `TurnSequencer`, with rounds, phases, and turns |
| Random numbers | None |

### BeatClicker Game Code

BeatClicker's game code (`core/` and `ui/`) was written against the thin engine and does not use the architecture described here. Refactoring it is out of scope; this work is for the board game. When an engine change would break BeatClicker, it gets the smallest compatibility change that keeps it working, such as registering a new System in `BCScaffold`, and nothing more. Any future refactor of BeatClicker should adopt the new architecture: scene entities, drawables, input actions, and controllers.

## 1. Components

### Previous Behavior

Before this work, `Component` had only `set_up` and `tear_down`. `GameElement.add_component` (now `Entity.add_component`) set the component up immediately, whether or not the element was set up. Components were torn down in the order they were added.

### Proposed Behavior

Match Constitution's `ComponentBase` and `EntityBase`:

- Add an `ObjectState` enum (`CREATED`, `READY`, `DESTROYED`) shared by components and entities.
- Add an `update(dt)` hook to `Component`. `Entity.update` forwards to its components before calling `_on_update`.
- `Entity.set_up` sets up components in order, then calls `_on_set_up`, then sets up children.
- `Entity.tear_down` calls `_on_tear_down`, tears down children in reverse, then tears down components in reverse.
- `add_component` takes ownership and sets the component up immediately only if the entity is already set up or is setting up.
- `add_child` takes ownership in the same way, so children can be added to a running entity.

The "or is setting up" clause preserves current usage: BeatClicker's entities add Broadcaster and Listener components inside `_on_set_up`, because the EventDispatcher is only reachable at that point.

Removing components at run time is deferred, as in Constitution.

### Ownership

Components do not hold a reference to their owner. A component's owner is not a single type: entities, systems, and other components (such as a transform owning child transforms) can all own components, and there is no common owner interface. A component that used its owner would have to depend on what kind of owner it has.

Instead, a component receives what it needs when it is created, usually a sibling component or a System. Its lifecycle is driven by its owner, whatever that owner is. The ownership rules (take ownership on add, set up immediately if the owner is already set up, tear down in reverse) belong to the owner.

If more than one kind of owner needs those rules, owners can hold a shared component-collection object that implements them, rather than duplicating the logic or introducing an owner interface. This waits until a second kind of owner exists.

## 2. Scene Entities and Transforms

### Vec2 and Affine2D

Small immutable value types in a new `engine/math/` package: `Vec2` for 2D points and directions, and `Affine2D` for 2D affine transforms, with composition, inversion, and point application. `Affine2D.compose` mirrors Constitution's `Mat4f::compose` (translation, rotation, and scale combined as T·R·S), and `@` plays the role of C++'s matrix `operator*`.

Constitution's `rigidInverse` is not mirrored. It is faster than a general inverse but silently wrong for any transform with scale, and in Python the speed difference does not matter. `Affine2D` provides only the general inverse.

The engine uses its own math types rather than pygame's. The engine is moving away from pygame, and new code should not add dependencies on it.

### TransformComponent

Holds a 2D position (world units), rotation (radians, matching Python's `math` module), and scale, and produces an `Affine2D` from local space to world space.

The matrix is rebuilt only when a value changes, and the rebuild happens when the matrix is read rather than during `update()`. Constitution rebuilds during `update()`, which leaves the matrix stale between a change and the next frame. Rebuilding on read is always current, and turn-based code and tests can read it without running a frame.

### SceneEntity

An `Entity` that owns a root `TransformComponent`. As in Constitution's `SceneEntity`, the default constructor creates a plain transform, and a second form takes ownership of a transform passed in. Subclasses such as the camera use the second form to supply a derived transform.

There is no transform tree yet. Following Constitution, it waits until something needs a second transform.

## 3. Drawing and Cameras

### CameraComponent and CameraEntity

`CameraComponent` is a `TransformComponent` subclass. Its inherited transform is its placement: its position is the world point at the center of the viewport, and its rotation rotates the view. Its lens adds a zoom level (pixels per world unit) and a viewport size, as Constitution keeps the lens separate from the placement. Its view transform is the inverse of its placement. It provides `world_to_screen` and `screen_to_world` transforms for a given viewport size. `world_to_screen` negates y, playing the role of Constitution's negative viewport height.

`CameraEntity` is a `SceneEntity` whose root transform is a `CameraComponent`, as in Constitution.

The rendering System (see [Drawables](#drawables)) owns a default `CameraEntity`. Constitution currently plans to give the default camera to WindowSystem; with drawing separated from the window, the camera belongs with drawing.

### Drawables

`DrawComponent` is an abstract component attached to a `SceneEntity`. It draws in world units through a transform supplied at draw time. On set up, it registers with a rendering System through the EventDispatcher (`draw_register`); on tear down, it unregisters (`draw_unregister`). This is the same pattern WidgetContexts use for the paint list. The rendering System owns the registry, so the system owns its data.

Drawables do not belong to WindowSystem. Even though rendering happens within a window, they are different concerns: WindowSystem owns the window, its surface, and presenting a finished frame, and the rendering System owns everything that is drawn.

Each drawable has a `layer` for ordering.

Concrete drawables provided by the engine:

- `HexGridDrawComponent`: fills and outlines a list of hexes, each with its own color, using a `HexLayout`.
- `LineDrawComponent`: draws lines in one color, such as the outlines of places from a `HexBoard`.
- `AreaDrawComponent`: tints the areas inside closed lines, such as the borders of places from a `HexBoard`, with one translucent color.
- `PolygonDrawComponent`: fills and outlines one polygon. It redraws the outline every frame, so it suits a few shapes and not many pieces.
- `SpriteDrawComponent`: draws a `Sprite`, tinted and outlined. A sprite is one original image, loaded from a file or painted from a polygon, that everything of the same kind shares. It is scaled, tinted, and outlined once for each size in whole pixels, and the finished images are kept, so most frames only copy them. They are made from half-size copies of the original, because shrinking a large image is slow. The outline follows the image's alpha and is added after scaling, so it fits any image and keeps its width at any zoom.

### Drawing Performance

Drawing is done by pygame on the CPU, so redrawing a large scene every frame uses up the frame's time quickly. The target is that drawing the board takes at most 5 ms of the 16.7 ms frame, leaving the rest for pieces, UI, and game logic.

**Static drawables.** A drawable that rarely changes, such as the board, is marked static. The rendering System keeps the static drawables on the lowest layers as an image, called the backdrop. A still view only copies the image. Panning slides it and draws the bands that came into view. Zooming stretches it, while a new image is drawn one slice per frame: after every 10% of zoom, when the image no longer reaches the edges, and when the zoom stops. No frame therefore pays for a whole image, however fast the zoom, and the view is slightly soft only while it zooms and for about a tenth of a second after. When zooming out faster than new images can be drawn, the edges are filled from the widest earlier view. Rotating, or changing a static drawable, redraws the whole image at once. The cost of a still or panning view therefore barely depends on how much static content there is, so markers and buildings that rarely change should be static too.

To let the image slide, the camera's view is rounded to whole pixels before drawing, and static drawables round their points down to whole pixels. Lines that cross the edge of the area being drawn come out up to a pixel off in pygame, so each area is drawn with a margin, and only its exact middle is kept.

**Batched geometry.** Drawing a hex grid costs mostly the number of calls and points, not the number of hexes. `HexGridDrawComponent` draws lines of hexes instead of single hexes, shares corners between them, and draws its most common color as rectangles underneath everything else.

**Everything else.** Labels and buttons keep an image of their text until it changes. The engine excludes everything loaded at startup from garbage collection, which otherwise causes pauses of up to 10 ms.

Average draw times for Space Game's 2,700-hex board at 1280 x 720, from its `tools/benchmark_board.py`:

| View | Plain colors, drawing each hex every frame | Now, with the starfield and translucent outlines |
|---|---|---|
| Whole board, still | 12.0 ms | 0.6 ms |
| Whole board, panning | 30.5 ms | 2.4 ms |
| Whole board, zooming | 32.4 ms | 5.0 ms |
| Zooming in and out rapidly | not measured | 5.5 ms |
| Close up, still | 23.4 ms | 0.6 ms |
| Close up, panning | 43.4 ms | 4.2 ms |
| Close up, zooming | 43.3 ms | 4.7 ms |

The current times are from a real window (`--window`), and the original ones are not, which makes the current ones slightly higher in comparison. Showing the finished frame takes about 0.6 ms more.

While zooming, 95% of frames take less than about 9 ms, and the slowest take 9 to 14 ms. Single slow frames come from several kinds of work landing on the same frame, which averages hide; the benchmark's `--slowest` option shows them. Creating screen-sized surfaces is slow enough to matter, so surfaces used while zooming are kept and reused. About half of a zooming frame is spent stretching the image. If that needs to be cheaper, the next step is to draw on the GPU.

### Asset Folders

Assets are named by their path inside an asset folder, such as `textures/starfield.png`. `engine.assets` holds the folders. The engine has its own, and a game adds one, which is searched first. Names therefore do not depend on the working directory, or on where the file that mentions them is.

### Materials

Repeating textures are done: `RepeatingTexture`, and `HexGridDrawComponent`, which fills each hex with a color or a texture. A texture that covers one hex or one stamp is planned.

A material is what a hex is filled with. Each hex refers to one by its index in a list. A material has:

- a color or a texture, and
- a span: the area that one copy of the texture covers. This is one hex, a whole stamp, or a fixed distance on the board, after which the texture repeats.

Texture coordinates run from 0 to 1 across the span. One concept therefore covers a rock texture on every asteroid, a single picture across a planet's hexes, and a starfield behind the whole board.

This is the data a shader would use: an index for each hex, and a set of textures. If drawing moves to the GPU, the indices become an index texture and the materials become a texture array, and only the drawing code changes.

pygame has no shaders, and looking up every pixel in Python is far too slow, so drawing does the same lookup once per hex:

- **The most common material** is drawn first, in large rectangles, as the most common color is now.
- **Other materials** are drawn over it, one copy per hex or stamp. Each copy is scaled and cut to shape once per zoom level, and reused wherever that material appears.

What to measure and watch for:

- Zooming rescales every visible texture each frame. Scaling a texture that is larger than the screen is slow, so only the visible part should be scaled.
- Hexes rarely land on whole pixels, so neighboring copies must overlap slightly to avoid seams.
- Shrinking a detailed texture a lot makes it shimmer while zooming. Keeping smaller versions of each texture avoids this.

### The Frame

The engine follows the standard game loop: input, update (with the fixed-timestep update), then render. Constitution's notes also plan a late update before render, for things that depend on other objects' final state, such as a camera following an object.

Render is owned by one System, the rendering System, which draws the whole frame in an order written in its own code:

1. Backdrop: the background color and static drawables, from a kept image.
2. Scene passes: the remaining drawables in layer order, through each camera. One camera for now; Constitution plans a list of camera passes held by the renderer.
3. UI pass: WidgetContexts in z-order, in screen space.
4. Present: ask WindowSystem to show the finished frame.

Pass order does not depend on System registration order. The rendering System is registered after WindowSystem because it needs the window's surface, which is a real dependency.

The UI paint list moves from WindowSystem to the rendering System. WidgetContexts are unchanged: they still announce themselves with `paint_register` and `paint_unregister`, and the rendering System listens for those events instead of WindowSystem. BeatClicker's only change is that `BCScaffold` registers the rendering System.

### Picking

Several things can be under the pointer at once. A click goes to the first of these that is there:

1. The UI. See [Input Priority](#input-priority).
2. Entities with a `HitboxComponent`, such as ships and buildings.
3. The hex, and the place it belongs to.

`PickingSystem` handles the second. Hitboxes register with it as drawables do with the rendering System. A hitbox is separate from what is drawn, so art can change without changing where something can be clicked. Hitboxes have layers, so that a ship can be picked before the building under it. `pick()` takes a margin, which lets small things be clicked from slightly outside. Where hitboxes or their margins overlap, the nearest is picked.

`HexBoard.get_hex_at` handles the third. It returns the exact hex, not only its place, because a place such as a planet may have different things on each of its hexes.

## 4. Input Actions and Controllers

### InputSystem

A System that maps raw input to named actions using a binding table (keys, mouse buttons, and the mouse wheel to action names). The game supplies the bindings; the engine gives no input a built-in meaning. Gameplay reads actions instead of keys.

The system publishes each action through the EventDispatcher as it happens: pressed, released, moved while held (for drags), or triggered (for the wheel). Pointer actions carry the screen position, drags carry the movement, and the wheel carries its direction. The system also tracks which actions are held, for continuous input.

The system takes only bound input. Unbound input passes through untouched, so it still reaches anything else that handles events.

Typical board game actions: `select`, `cancel`, `pan`, `zoom`, `end_turn`, `quit`.

This is also the natural home for pygame event polling, which `suggestions.md` item 3 proposes moving out of `engine.py`. That move can happen with this work or separately.

### Quitting

ESC is not special. It is bound to a `quit` action like any other control, and a `QuitController` that listens for `quit` shuts the engine down. WindowSystem no longer checks for ESC itself. Closing the window remains a window event, handled by the engine, since it is not input.

BeatClicker gets the compatibility change this requires: it registers the InputSystem, binds ESC to `quit`, and adds a `QuitController`.

### Input Priority

The UI gets the first chance at input, through `UISystem`, which must be registered before the InputSystem. What the UI uses goes no further. WidgetContexts no longer take input from the entity tree, which offered it in the wrong order.

- **From the top down.** Contexts are offered input in the reverse of their paint order. Hidden ones are skipped.
- **Covering.** A widget says whether it covers a point. A press on something that covers the pointer stops there, even if the widget has no use for it, such as the background of a panel. Nothing behind it can be clicked, whether that is another panel or the game. A disabled button is dimmed and does nothing, but still covers what is behind it.
- **Whoever gets the press gets the rest.** Movement and the release go to the same side as the press, wherever the pointer goes. The game never sees the release of a press it did not get, and a drag in the game is not interrupted by passing over a panel.
- **The wheel** belongs to whatever is under the pointer.

### Controller

An `Entity` base class that receives actions and acts on a target it possesses. The controller holds a reference to its target and does not own it.

- `possess(target)` and `release()` link and unlink the target.
- A disabled controller ignores actions.

Games subclass `Controller` for human players and, later, AI players.

For a hot-seat game, one controller serves every player, and possesses whichever participant's turn it is. Camera panning and zooming use a separate controller that possesses the camera entity all the time.

### Motion

`MotionComponent` moves a transform with simple physics, independent of any controls. It holds a velocity, a thrust (an acceleration applied until cleared), and a damping rate, and accepts impulses (one-time changes to velocity). Each update it adds the thrust to the velocity, applies damping, and moves the transform. Damping is computed so that it behaves the same at any frame rate.

Low damping coasts; high damping stops almost at once and feels rigid. Defaults give movement a slight nudge rather than a glide.

Anything that moves, including a camera, a piece, an AI, or a scripted command, drives a `MotionComponent` the same way: by setting thrust or applying impulses.

Movement that must be exactly repeatable belongs in the fixed-timestep update. Components currently have only `update()`; a fixed-update hook can be added when something needs it.

### CameraController

A `Controller` that possesses a `CameraEntity` and moves it through a `MotionComponent`:

- **Keyboard panning**: holding a pan action sets thrust; releasing it clears thrust, so the camera eases to a stop.
- **Drag panning**: while dragging, the camera follows the cursor exactly. On release, it keeps the drag's velocity and coasts to a stop.
- **Wheel zooming**: each wheel step is an impulse to a zoom velocity, which then decays. Zoom works on the same model in one dimension, around the cursor, so the point under the cursor stays fixed. Zoom is limited to a minimum and maximum.

## 5. Turn and Phase Sequencing

`TurnSequencer` is an `Entity` that tracks turn order. It is an entity rather than a System because it is session state and should be torn down with its GameMode.

- It holds an ordered list of participants and an ordered list of phases, both defined by the game. It tracks the round, the phase, and whose turn it is.
- Every participant takes a turn in each phase before the next phase begins. A phase can also have no turns. It is then a single step in which nobody acts, such as for income that everyone receives at once.
- `advance()` moves it to the next turn, phase, or round.
- It contains no rules. What is allowed in a phase, what happens in one without turns, and any limit on rounds are up to the game.
- It announces nothing. A game usually has to get things ready before anyone hears that a turn has started, so the game does the announcing.

### Limited Actions (Planned)

A phase can limit how many actions a turn has. Turns then go around within the phase until every participant has passed. `TurnPhase` gets `actions_per_turn`, which is None for no limit. In a phase without a limit, each participant has one turn, as now.

`TurnSequencer` additionally stores how many actions the current turn has used, and who has passed in this phase. Both are cleared when the phase changes.

| Member | What it does |
|---|---|
| `actions_left` | How many actions the turn has left, or None for no limit. The last participant who has not passed has no limit. |
| `has_acted` | Whether the current turn has used any |
| `record_action()` | Counts one action. The game calls it, because only the game knows what an action is. |
| `end_turn()` | Moves on to the next participant who has not passed. In a phase without a limit, it is the same as passing. |
| `pass_turn()` | Marks the participant as done with the phase, then moves on. After the last one, the next phase begins. |
| `end_phase()` | Moves on from a phase without turns |

- The last three replace `advance()`, which could not tell ending a turn from passing.
- A turn never ends by itself, even with no actions left.
- With `rotates_first`, a setting of the sequencer, a different participant goes first in each round. Who that is follows from the round number, so it is not stored.

## 6. Random Number Streams

Games often need several independent random sequences. For example, Granblue Fantasy: Re-Link repeats the same sigil rolls when a save is reloaded, but resets them when a quest is completed. That roll sequence is separate from cosmetic randomness such as particle effects, and from other kinds of rolls.

`RandomSystem` provides named streams rather than wrapping the `random` module:

- `get_stream(name)` returns a plain `random.Random`, creating it on first use.
- Each stream's seed is derived from a master seed and the stream name. Seeding `random.Random` with a string is deterministic across runs; the built-in `hash()` is not, and must not be used for this.
- `reseed_stream(name, seed=None)` restarts a stream.
- `get_stream_state(name)` and `set_stream_state(name, state)` save and restore a stream's position.

Gameplay streams and cosmetic streams are kept separate, so drawing an effect never changes the next dice roll. This keeps replays and tests deterministic.

## 7. Hex Boards

These build on `engine/hex/`.

### Map Loading

The engine loads hex map files. The format is defined in `map-format.md`, and the loading procedure in `map-loading.md`. The format has nothing game-specific in it, so the loader belongs in the engine.

A successful load produces the file's settings, its tile and stamp definitions, the board (each hex's tile and the objects it belongs to), and the objects (each with its stamp, position, and hexes). The loader has no engine lifecycle; it is a plain function from a file to that result.

### HexBoard

A `SceneEntity` that divides a set of hexes into places. A `BoardPlace` is somewhere a piece can be. It usually covers one hex, but a group of hexes, such as a planet, can form one place together. Each place lists the pieces in it, with no limit on how many. The board does not draw itself; the game adds a `HexGridDrawComponent`.

The places form a graph. Each one refers to the places next to it, which are found once, when the board is created. A place is one node whatever its size, so a planet that covers 19 hexes is a single step with 18 neighbors.

The board also keeps what is across each of a hex's six edges, in order of direction. That is enough to outline any set of places without looking at coordinates: an edge belongs to the border if whatever is across it is not in the set. `get_border` follows those edges to make one closed line for each separate area, and one for each hole. `get_hex_outlines` adds the edges between the hexes.

The board publishes no events yet. They can be added when something needs to listen for them.

### HexPlacementComponent

Attached to a piece's `SceneEntity`. Where a piece is belongs to the piece, so the component decides it, and moves the piece's transform to match. The list of pieces in each place is only a lookup in the other direction: the place does not own the pieces, and only the component changes the list. The component adds the piece when it is set up and removes it when it is torn down, so a destroyed piece does not stay behind on the board.

### Pathfinding

`find_reachable` finds everywhere within a movement allowance, and the cheapest path to each. It searches any graph, and is told how to get a node's neighbors. On a board, the nodes are its places. The game supplies the rules: what each place costs to enter, if it can be entered at all, whether a piece can stop there, and whether it must. A piece can often pass through a place that it cannot stop in. A* for point-to-point paths can follow.

Entering a place costs the same however many hexes it covers. A game in which pieces cross large places hex by hex can search single hexes instead, with `HexCoord.get_neighbors`, but that is several times slower.

## Other Planned Work

Engine work that is not part of the board-game steps below.

- **Hover highlighting.** Show what a click would pick while the pointer is over it. `PickingSystem` can already find it. `InputSystem` does not publish pointer movement unless a button is held, so it needs an action for that.

- **Default font.** pygame's default font joins the dot of a lowercase i to its stem at sizes 18 and 20, which makes it look like a capital. Buttons use size 20 by default. The engine should have a font of its own.

- **Frame timing and overlay.** Done. Chrono measures the time each frame spends on events, fixed update, update, and render, and keeps about a second of recent frames in a `FrameTimings`. Work time is the performance measure: with the frame rate capped, frames per second only drops once a frame's work no longer fits in its budget. `FrameStatsContext` shows the frame rate, the average and worst update and draw times, and the share of the frame budget used. A `VisibilityController` shows and hides it with an action, such as F3 bound to `toggle_frame_stats`.

## Implementation Order

Each step includes tests.

1. Component lifecycle changes. Done.
2. `Affine2D`, `TransformComponent`, and `SceneEntity`. Done.
3. Camera, drawables, and the RenderSystem. Done.
   Milestone: Space Game draws a hex grid.
4. The map loader, following `map-format.md` and `map-loading.md`. Done.
   Milestone: Space Game draws its board from a map file.
5. `InputSystem`, `Controller`, `QuitController`, `MotionComponent`, and `CameraController`. Done.
   Milestone: pan and zoom the board; clicking selects a hex; ESC quits through the input system.
6. `HexBoard` occupancy, `HexPlacementComponent`, and reachability search. Done.
   Milestone: pieces on the board, with legal moves highlighted.
7. `UISystem` and `TurnSequencer`. Done.
   Milestone: hot-seat turns, with each ship moving up to its speed.
8. `RandomSystem`, when a game needs dice. Space Game uses them only for combat.

## Open Questions

1. Should the engine provide a base `Command` type for controller actions? Commands would support AI players, undo, and replays.
2. Where should a dice-rolling helper live: the engine, or the game?
