# Map Format

Version 1 (draft)

## Overview

A map is a JSON file describing a hex board. The board is stored like an image: a rectangular grid of cells, where each cell holds a single-character key. Keys refer to entries in a palette, which identifies what the cell is and can carry metadata.

Placeable objects (planets, asteroids, and anything else that can be owned or moved) are stored separately from the grid. Each object type has a footprint, which is itself a small grid in the same style as the board. Each object on the board is a placement of a type at a position.

## Top-Level Structure

```json
{
  "format_version": 1,
  "orientation": "pointy",
  "origin": [0, 0],
  "origin_shifted": false,
  "width": 60,
  "height": 45,
  "palette": { },
  "tiles": [ ],
  "object_types": { },
  "objects": [ ]
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `format_version` | integer | Yes | Format version. This document describes version 1. |
| `orientation` | string | No | `"pointy"` or `"flat"`. Defaults to `"pointy"`. |
| `origin` | `[col, row]` | No | Board coordinate of the top-left cell of the grid. Defaults to `[0, 0]`. |
| `origin_shifted` | boolean | No | Whether the first line of the grid is shifted by half a hex. Defaults to `false`. |
| `width` | integer | Yes | Number of columns. |
| `height` | integer | Yes | Number of rows. |
| `palette` | object | Yes | Tile palette. See [Palette](#palette). |
| `tiles` | array of strings | Yes | Tile grid. See [Tile Grid](#tile-grid). |
| `object_types` | object | No | Object type definitions. See [Object Types](#object-types). |
| `objects` | array | No | Object placements. See [Objects](#objects). |

## Orientation and Shifting

Hexes are either pointy-top or flat-top. The orientation decides which grid lines are offset by half a hex:

- **Pointy-top**: rows are offset. A shifted row is shifted right by half a hex.
- **Flat-top**: columns are offset. A shifted column is shifted down by half a hex.

Shifting alternates. If `origin_shifted` is `false`, the first line (row 0 for pointy-top, column 0 for flat-top) is unshifted, the second is shifted, and so on. If `true`, the pattern is reversed.

The lines that get shifted are also the grid's straight lines: each row of a pointy-top grid, and each column of a flat-top grid, is a straight line of hexes. This is the straight axis, and the tile grid is stored along it. See [Tile Grid](#tile-grid).

Orientation applies to the whole file, including all footprints. A footprint cannot have a different orientation from the board it is placed on.

## Coordinates

Cells are addressed by offset coordinates `[col, row]`. Columns increase to the right and rows increase downward, in reading order, as the file stores them.

The engine's world is y-up. `HexLayout` places a grid in the world so that it appears as stored, with row 0 at the top. See `hex-coordinates.md`.

- **Grid coordinates** index into this file's `tiles` array, starting at `[0, 0]`.
- **Board coordinates** are grid coordinates plus `origin`.

`origin` allows several maps to be joined into one board. When joining, each map's `origin_shifted` must agree with the board-wide shift pattern at its origin. A loader must reject maps that disagree.

## Palette

The palette maps single-character keys to tile definitions.

```json
"palette": {
  ".": {"id": "space", "color": "#E9E9E9"},
  "~": {"id": "nebula", "color": "#5E3A8C", "name": "Nebula"}
}
```

Keys:

- Must be exactly one character.
- Must not be whitespace.
- Must not be `-`, which is reserved for null.

Each entry has:

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | Yes | Tile type identifier used by the game. |
| `color` | string | No | Display color as `#RRGGBB`. |

Entries may include any additional fields as metadata. A loader must preserve fields it does not recognize.

## Tile Grid

`tiles` holds one string per line of hexes, where a line runs along the straight axis of the grid. Each character is a palette key or `-` (null).

| Orientation | Each string is | Strings ordered | Characters ordered | Strings | Characters per string |
|---|---|---|---|---|---|
| Pointy-top | One row | Top to bottom | Left to right | `height` | `width` |
| Flat-top | One column | Left to right | Top to bottom | `width` | `height` |

Storage follows the straight axis because only that axis forms straight lines on the board. In a flat-top grid, a row zigzags: every other hex sits half a hex lower than its neighbors. Storing flat-top hexes row by row would put half of each line out of alignment. Storing them column by column keeps every string a straight line, and the file reads as the board transposed.

- Whitespace is ignored. This allows shifted lines to be indented so the file reads like the board.
- After whitespace is removed, every string must contain the same number of characters, as given in the table above.

### Null

`-` means there is no hex at that position. It is distinct from empty space: a null cell is not part of the board, cannot be entered, and cannot hold objects. Null cells allow non-rectangular boards.

`-` is reserved by the format and cannot be redefined in a palette.

## Object Types

An object type defines a footprint: the set of cells an object covers.

```json
"object_types": {
  "planet": {
    "origin_shifted": false,
    "anchor": [2, 2],
    "footprint": [
      "-###-",
      " ####-",
      "#####",
      " ####-",
      "-###-"
    ],
    "color": "#A0D76B"
  },
  "asteroid": {
    "anchor": [0, 0],
    "footprint": ["#"],
    "color": "#6699CC"
  }
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `footprint` | array of strings | Yes | Footprint grid, stored along the straight axis like `tiles`. `#` is an occupied cell and `-` is null. Whitespace is ignored. All strings must be the same length after whitespace is removed. |
| `anchor` | `[col, row]` | Yes | Footprint grid coordinate of the cell used for placement. Must be an occupied cell. |
| `origin_shifted` | boolean | No | Shifting of the footprint grid, with the same meaning as at the top level. Defaults to `false`. |

Object types may include any additional fields as metadata. A loader must preserve fields it does not recognize.

## Objects

Each object places one instance of an object type on the board.

```json
"objects": [
  {"type": "planet", "at": [21, 5]},
  {"type": "asteroid", "at": [38, 0], "name": "Kepler's Rock"}
]
```

| Field | Type | Required | Description |
|---|---|---|---|
| `type` | string | Yes | Key in `object_types`. |
| `at` | `[col, row]` | Yes | Board coordinate where the anchor cell is placed. |

Objects may include any additional fields as metadata. A loader must preserve fields it does not recognize.

### Placement Rules

- Every cell an object covers must be a non-null tile.
- Objects must not overlap.

## Placement Math

Moving a footprint across the board never changes its shape. However, offset coordinates cannot be added directly: the column offset to a given neighbor differs between shifted and unshifted lines, so naive addition slants the shape on alternate lines. Placement must be done in axial coordinates, where translation is plain addition.

### Offset to Axial (Pointy-Top)

Let `s` be 1 if odd-numbered rows are shifted, or 0 if even-numbered rows are shifted. For board coordinates, where `origin` is `[ox, oy]`:

```
s = (oy & 1) if origin_shifted else ((oy + 1) & 1)
```

For a footprint grid, the origin is `[0, 0]`, so `s` is 0 if its `origin_shifted` is `true` and 1 otherwise. Then:

```
s = 1:  q = col - (row - (row & 1)) // 2
s = 0:  q = col - (row + (row & 1)) // 2
r = row
```

The inverse:

```
s = 1:  col = q + (r - (r & 1)) // 2
s = 0:  col = q + (r + (r & 1)) // 2
row = r
```

`//` is floor division and `&` is bitwise AND on two's-complement integers, so negative coordinates work.

### Offset to Axial (Flat-Top)

The same formulas apply with the roles of rows and columns swapped:

```
s = 1:  r = row - (col - (col & 1)) // 2
s = 0:  r = row - (col + (col & 1)) // 2
q = col
```

### Placing a Footprint

1. Convert the anchor and every occupied footprint cell to axial, using the footprint's own `origin_shifted`.
2. Subtract the anchor's axial coordinate from each cell to get offsets relative to the anchor.
3. Convert the object's `at` position to axial, using the board's shift pattern.
4. Add each offset to the `at` position.
5. Convert the results back to board offset coordinates.

Axial coordinates also make 60-degree rotation straightforward, if a later version supports rotated objects.

## Open Questions

- Should tile rules (resource yield, passability) live in the palette, or in a shared terrain-definition file keyed by `id`?
- Should footprint cells be able to carry palette keys, so an object can have distinct parts (for example, a planet's center hex)?
- What file extension should maps use?
