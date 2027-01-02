# BeatClicker Project Guidelines

## Testing Policy

Do NOT write inline Python scripts (`poetry run python -c "..."`) for verification. This is throwaway code and a waste of time. To verify code works, either:
1. Trust the code
2. Run the actual game
3. Write proper pytest tests if verification is truly needed

## Environment

This is a Poetry-managed Python 3.12 project.

### Running Commands

```bash
# Run the game
poetry run python -m beatclicker.main

# Run tests
poetry run pytest
```

### Project Structure

- `src/beatclicker/` - Main source code
- `config/` - JSON configuration files (instruments, etc.)
- `assets/` - Audio files, soundfonts

## Architecture

### Core Concepts

- **Instrument** (`core/instrument.py`) - Data class defining instrument properties (identity, economy, MIDI config)
- **Catalog** (`core/catalog.py`) - Static registry of all instruments, loaded from `config/instruments.json`
- **PlayerState** (`core/player_state.py`) - Persistent player data (notes, inventory, calibration)
- **MusicController** (`core/music_controller.py`) - Runs the beat and plays instruments (owns BeatTracker, PatternManager)
- **BCGameMode** (`core/bc_game_mode.py`) - Owns the game's entities, state, and UI
- **BCScaffold** (`core/bc_scaffold.py`) - Registers the engine's systems and sets the starting game mode
- **Engine** (`engine/engine.py`) - Reusable engine; runs the main loop. Contains nothing specific to BeatClicker

### Configuration

Instrument definitions live in `config/instruments.json`. Each instrument has:
- Identity: `id`, `name`
- Economy: `base_cost`, `cost_scale` (purchases until cost doubles), `income_per_beat`
- MIDI: `midi_program`, `midi_channel`, `default_note`, `is_percussion`
- Modulation: `velocity`, `attack`, `release`, `cutoff`

## Editing

When making multiple edits to the same file, batch them into a single Edit call where possible. Reading a file, making one small edit, reading again, making another edit wastes tokens.

## Git

NEVER use `git add -A` or `git add .`. Always specify file names explicitly to avoid committing untracked files.

Rebases must keep commit dates. Always use `git rebase --committer-date-is-author-date`.

## Dependencies

- `pygame` - Graphics and input
- `pyfluidsynth` - MIDI audio synthesis (requires FluidSynth library installed on system)
