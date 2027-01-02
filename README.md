# BeatClicker

BeatClicker is a 2D game engine in Python. It provides scenes, drawing, input, UI, hex boards, and turn order, so that a game only has to supply its own rules and content. It is named after the rhythm game it was first written for, which is still included in this repository.

The engine lives in `beatclicker.engine` and contains nothing specific to that game.

## Features

- **Scenes**: entities with lifecycles, components, and transforms, organized into game modes
- **Drawing**: polygons, lines, sprites, and hex grids in world units, seen through a camera that can pan and zoom
- **Input**: keys, mouse buttons, clicks, and the wheel bound to named actions, which controllers act on
- **Picking**: finding the entity under the pointer
- **UI**: panels, labels, and buttons, which get input before the game does
- **Hex boards**: coordinates, map files, piece placement, and search for reachable hexes
- **Turns**: rounds, phases, limited actions, and passing
- **Audio**: MIDI instruments played through FluidSynth
- **Timing**: frame limiting, optional fixed time steps, and a performance overlay

## Requirements

- Python 3.12
- [FluidSynth](https://www.fluidsynth.org/), only for games that play sound
  - Linux: `sudo apt install fluidsynth`
  - Windows: install FluidSynth so that its DLLs are in `C:\tools\fluidsynth\bin`, where pyfluidsynth looks for them

If audio cannot start, `AudioSystem` raises an `AudioError` that says why.

## Using the Engine

To use the engine in another Poetry project, add it as a Git dependency, pinned to a commit:

```toml
dependencies = [
    "beatclicker @ git+https://github.com/s-partridge/BeatClicker.git@<commit>"
]
```

To change the engine while working on a game, add this repository as a submodule instead:

```toml
[project]
dependencies = ["beatclicker"]

[tool.poetry.dependencies]
beatclicker = {path = "external/beatclicker", develop = true}
```

### Example

This opens a window with a spinning triangle. Press ESC to quit.

```python
import pygame

from beatclicker.engine import GameMode, Scaffold, SceneEntity, engine
from beatclicker.engine.components.polygon_draw_component import PolygonDrawComponent
from beatclicker.engine.controllers.quit_controller import QuitController
from beatclicker.engine.math.vec2 import Vec2
from beatclicker.engine.systems import InputSystem, RenderSystem, WindowSystem


class Triangle(SceneEntity):
    def _on_set_up(self):
        super()._on_set_up()
        points = [Vec2(0, 100), Vec2(-87, -50), Vec2(87, -50)]
        self.add_component(PolygonDrawComponent(self.root_transform, points, (255, 215, 0)))

    def _on_update(self, dt):
        super()._on_update(dt)
        self.root_transform.rotation += dt


class ExampleMode(GameMode):
    def _on_enter(self):
        super()._on_enter()
        self.register_entity(Triangle())
        self.register_entity(QuitController())


class ExampleScaffold(Scaffold):
    def _initialize_systems(self, engine):
        super()._initialize_systems(engine)
        window = WindowSystem(800, 600, "Example")
        engine.register_system(window)
        engine.register_system(RenderSystem(window))

        input_system = InputSystem()
        input_system.bind_key(pygame.K_ESCAPE, "quit")
        engine.register_system(input_system)

    def _initialize_game(self, engine):
        super()._initialize_game(engine)
        engine.set_mode(ExampleMode())


pygame.init()
ExampleScaffold().build(engine)
engine.run()
pygame.quit()
```

### How It Fits Together

- The **Engine** runs the main loop. There is one, `beatclicker.engine.engine`.
- A **Scaffold** connects a game to the engine. It registers systems, sets the first game mode, and is then discarded.
- **Systems** are infrastructure, such as the window, rendering, input, and audio.
- A **GameMode** is one part of a game, such as a menu or a match. It owns the entities in it.
- **Entities** are the objects in a game mode. They can have child entities.
- **Components** add functionality to entities, such as a transform or something to draw.

[architecture.md](architecture.md) covers each of these in detail.

The engine currently uses [pygame](https://www.pygame.org/) for its window, drawing, and input. The plan is to separate the two over time; games should use the engine's own classes instead of calling pygame directly wherever they can.

## The Game

BeatClicker is a rhythm-based incremental game. Click in time with the beat to earn notes, and spend them on instruments that earn more on every beat.

It was written against an early version of the engine and does not use much of what has been added since, so it is not a good example to follow for new projects.

### Running

The game needs FluidSynth, [Poetry](https://python-poetry.org/), and [Git LFS](https://git-lfs.com/), which stores its 148 MB soundfont.

```bash
git lfs install
git clone https://github.com/s-partridge/BeatClicker.git
cd BeatClicker
poetry install
poetry run python -m beatclicker.main
```

Run it from the root of the repository, because it looks for its files relative to the current directory. If the repository was cloned before Git LFS was installed, run `git lfs pull` to get the soundfont.

### Playing

- **Click the beat icon** as each beat arrives. A Good click earns 2 notes and a Perfect click earns 3.
- **Build a chain** by hitting consecutive beats, which multiplies what clicks earn by up to 4. Missing a beat or clicking at the wrong time breaks it.
- **Buy instruments** in the store. They play along and earn notes on every beat, except beats with a mistimed click.
- **Adjust the settings** if the timing feels off. Offset corrects for audio delay, BPM sets the tempo, and Speed sets how many beats are visible.
- **Save or load** from the menu in the top right. The game also saves when it closes.
- **Press ESC** to quit.

Instruments are defined in `config/instruments.json`.

## Project Structure

```
src/beatclicker/
├── engine/    # The engine
├── core/      # The game: rules, state, and connection to the engine
├── ui/        # The game: widgets
└── main.py    # The game: entry point
assets/        # The game's soundfont
config/        # The game's instrument definitions
docs/          # Design documents and file formats
tests/         # Engine tests
```

## Development

```bash
poetry install
poetry run pytest
```

Code follows [style-guide.md](style-guide.md).

## Documentation

| Document | Contents |
|---|---|
| [architecture.md](architecture.md) | How the engine is organized, and why |
| [docs/board-game-features.md](docs/board-game-features.md) | Design and status of cameras, input, turns, and hex boards |
| [docs/hex-coordinates.md](docs/hex-coordinates.md) | The hex coordinate systems and when each is used |
| [docs/map-format.md](docs/map-format.md) | The hex map file format |
| [docs/map-loading.md](docs/map-loading.md) | How hex map files are loaded |
| [docs/melodic-pattern-system.md](docs/melodic-pattern-system.md) | How the game generates its music |
| [suggestions.md](suggestions.md) | Known improvements to make to the engine |

## Credits

The game uses the [Fluid (R3) soundfont](assets/audio/FluidR3_GM/README.txt) by Frank Wen, released under the MIT license.
