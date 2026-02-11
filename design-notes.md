# BeatClicker Design Notes

## Concept Overview

BeatClicker is a rhythm-based incremental game. Players accumulate currency through automatic beat generation and can amplify their earnings through precisely-timed clicks synchronized to the rhythm.

## Core Mechanics

### Currency

**Notes** - The primary currency, playing on the dual meaning of musical notes and currency notes.

### Beat Generation

- A base instrument (drum) strikes automatically at a fixed tempo (initially 60 BPM / once per second)
- Each beat generates a base amount of Notes
- Additional unlocked instruments layer onto the beat, increasing base production per beat

### Active Play: Timing Bonus

The timing system uses a hybrid approach:

- **On-beat clicks**: Clicking within the timing window applies a multiplier (2x-3x) to that beat's production
- **Off-beat clicks**: No bonus, but no penalty - preserves the "idle" nature
- **Idle play**: Base production continues without player input

This design rewards engagement without punishing inactivity.

### Progression

Potential unlock paths:

- New instruments (drums → bass → guitar → synth → etc.)
- Instrument quality upgrades (better production multipliers)
- Tempo increases (more beats per minute = more production opportunities, but tighter timing)
- Harmony bonuses (instrument combinations that multiply each other)
- Song structures (verse/chorus phases with different multiplier opportunities)

## Technical Architecture

### Platform

- Python 3.x with PyGame
- 2D interface

### Audio Approach

**Phase 1 (Prototype):**
Pre-rendered audio samples (WAV/OGG) via `pygame.mixer`. This provides:

- Consistent playback across systems
- Low latency
- Simple implementation

**Phase 2 (If needed):**
FluidSynth with soundfonts for MIDI-style control with dynamic pitch manipulation.

### Core Components

1. **Beat Tracker**: Central timing backbone - manages tempo, beat events, and timing windows
2. **Input Handler**: Detects clicks and evaluates timing accuracy against current beat
3. **Currency Manager**: Tracks Notes, calculates production per beat, applies multipliers
4. **Instrument Manager**: Handles unlocked instruments and their contributions
5. **Renderer**: PyGame-based 2D visualization of rhythm, instruments, and UI

### Timing Window Design

The timing window determines how forgiving the click detection is:

- **Perfect**: ±50ms from beat center (3x multiplier)
- **Good**: ±100ms from beat center (2x multiplier)
- **Miss**: Outside window (1x / no bonus)

These values are initial estimates and will require playtesting to tune.

## Open Questions

- What visual feedback best communicates the beat and timing accuracy?
- How should tempo changes be introduced (unlock vs. upgrade vs. player choice)?
- Should missed active clicks have any penalty, or remain purely bonus-oriented?
- What's the right exponential curve for instrument costs and production values?
