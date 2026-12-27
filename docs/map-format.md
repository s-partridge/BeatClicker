# Hex Map Format

Version 1 (draft)

## Overview

A hex map file describes a grid of hexes, such as the fixed starting board of a game. Saved games are a separate format.

A map is built from two kinds of definitions:

- **Tiles** are the unit. A tile is one kind of hex, with properties such as a display color.
- **Stamps** are reusable patterns. A stamp is a small grid of tile ids, stamp ids, and nulls. Writing a stamp's id in a cell places that stamp there, so stamps can be built from other stamps.

One stamp, identified by the header's `root` line, is the root, and the file describes it: a flat grid in which each hex has exactly one tile, and may belong to any number of objects.

## File Structure

### Lines

- The file is UTF-8 text.
- The file is read line by line. Line breaks are significant; all other whitespace, including indentation and spacing between tokens, is cosmetic.
- `;` begins a comment, which runs to the end of the line. A `;` inside a quoted value is not a comment.
- Blank lines are ignored.

Each line begins with a keyword, its first word, which says what the line is. The keyword is followed by its fields in order.

Lines inside a grid are the exception: they hold codes, not keywords. A grid has exactly the number of lines its stamp's `size` requires, followed by `end`, so a code is never mistaken for a keyword.

| Keyword | Where | Purpose |
|---|---|---|
| `hexmap` | First line | Format version |
| `root`, `orientation`, `offset`, `code_width` | Header | File-wide settings |
| `tile` | Top level | Begins a tile block |
| `stamp` | Top level | Begins a stamp block |
| `size`, `origin`, `offset` | Stamp block | Stamp settings. `offset` may also appear in the header. |
| `flag` | Stamp block | Turns on one setting |
| `property` | Tile or stamp block | One property |
| `tiles` | Stamp block | Begins the stamp's grid |
| `end` | Tile or stamp block | Ends the grid, the tile block, or the stamp block |

### Header

The first line is `hexmap` followed by the format version:

```
hexmap 1
```

The header lines follow, in any order:

| Line | Required | Meaning |
|---|---|---|
| `root CODE` | Yes | The code of the root stamp, which the file describes |
| `orientation pointy` or `orientation flat` | No | Orientation of every hex in the file. Defaults to `pointy`. |
| `offset first` or `offset second` | No | Which line of a grid is shifted by half a hex: the grid's own first line or second line, as written in the file. Lines alternate from there. Lines are rows for pointy-top grids and columns for flat-top grids. Applies to every stamp that does not set its own `offset`. Defaults to `second`. |
| `code_width N` | No | Number of characters in every code. Defaults to `1`. Only `1` is supported for now. |

### Codes

Every tile and stamp has a code, which is how grids refer to it.

- A code is exactly `code_width` characters, each an ASCII letter or digit.
- Codes are case-sensitive: `a` and `A` are different codes.
- Codes are unique across all tiles and stamps in the file.

**Null** is written as `code_width` hyphens (`-` when the width is 1). A null cell is not part of the grid's shape.

### Names

Tile names, stamp names, and property names follow the same rules:

- A name consists of ASCII letters, digits, hyphens, and underscores. It may begin with any of these.
- Names are case-sensitive.
- Tile and stamp names are unique across all tiles and stamps in the file.

### Properties

A property is written on its own line in a tile or stamp block, as `property name=value`, with no spaces around `=`. Values containing spaces or `;` are enclosed in double quotes. Within quotes, `\"` is a double quote and `\\` is a backslash.

Property values are text and may contain any characters. A block may set each property only once. This spec defines a few property names, such as `color`, in the sections on tiles and stamps. Any other property name is allowed, and its meaning is up to the game.

### Images

An image is named by its path inside an asset folder, with forward slashes, such as `textures/starfield.png`. The program that loads the map decides where its asset folders are. A name does not depend on where the map file is, and cannot be an absolute path or contain `..`.

### Flags

A flag is a single word with no value, such as `noclip`. A flag is written on its own line in a stamp block, as `flag name`. Writing a flag turns its setting on; leaving it out keeps the default.

### Definition Order

Tiles and stamps may appear in any order, and a code may be used before it is defined.

By convention, the root comes first, followed by the other definitions in the order they are first referenced. Writers follow this convention.

### Coordinates

All coordinates are zero-indexed offset coordinates `[col, row]`. `[0, 0]` is the top-left cell, columns increase to the right, and rows increase downward.

## Tiles

```
tile CODE NAME
  [property lines]
end
```

A tile is one hex. `NAME` is the identifier the game uses for this kind of hex.

Properties with meanings defined by the format:

| Property | Meaning |
|---|---|
| `color` | Display color, written `#RRGGBB`. Used where the tile's image is not drawn. |
| `image` | Name of an image drawn in the hex, clipped to the hex's shape. See [Images](#images). |
| `image_width` | Width of the tile's image, in hex widths: a number greater than 0, such as `20` or `2.5`. The image keeps its proportions, and repeats across the grid, continuing from each hex to the next. Without `image_width`, each hex has its own copy of the image. |

Not yet implemented: a tile's `image` without `image_width`.

## Stamps

```
stamp CODE NAME
  size WIDTH HEIGHT
  [origin COL ROW]
  [offset first|second]
  [flag lines]
  [property lines]
  tiles
    ... grid ...
  end
end
```

| Line | Required | Meaning |
|---|---|---|
| `size WIDTH HEIGHT` | Yes | Grid size in cells |
| `origin COL ROW` | No | The cell that sits on the cell where the stamp's code is written. Defaults to the center cell: column `(WIDTH - 1) // 2`, row `(HEIGHT - 1) // 2`, which rounds toward the top left for even sizes. Required when the center cell is null. Must not be null. |
| `offset first` or `offset second` | No | Which line of this stamp's grid is shifted by half a hex, counted from the grid's own first line, not from its origin. Defaults to the header's `offset`. |
| `flag NAME` | No | Turns on one setting; see below |
| `property NAME=VALUE` | No | One property of the stamp |
| `tiles` ... `end` | Yes | The grid |

`size` must come before `tiles`, because the grid's dimensions are needed to read it. The other lines may appear in any order.

Flags a stamp accepts:

| Flag | Meaning |
|---|---|
| `object` | Each placement of this stamp is one game object, and the hexes it covers belong to that object. See [Objects](#objects). |
| `noclip` | Stamps placed in this stamp may extend outside its shape. Without this flag, they are clipped to it. |

Properties with meanings defined by the format:

| Property | Meaning |
|---|---|
| `image` | Name of an image covering the whole stamp, clipped to the stamp's shape. See [Images](#images). Not yet implemented. |

### Grid

Each line of the grid is a straight line of hexes:

- For pointy-top grids, each line is a row, listed top to bottom, with `WIDTH` codes from left to right. There are `HEIGHT` lines.
- For flat-top grids, each line is a column, listed left to right, with `HEIGHT` codes from top to bottom. There are `WIDTH` lines.

Each code is a tile code, a stamp code, or null.

Writers indent shifted lines by one space so that the file approximates the layout of the grid. Readers ignore the indentation; the stamp's offset alone defines which lines are shifted.

### Null

A null cell is not part of the stamp's shape:

- When the stamp is placed, its null cells write nothing.
- Unless the stamp has `noclip`, stamps placed in it are cut off at its null cells.
- In the root, null cells are not part of the grid. This allows grids that are not rectangular, such as irregular boards.

### Placement

A stamp code in a grid cell places that stamp there. Placement is how stamps are built from tiles and other stamps. A placed stamp is itself built the same way, from its own grid, before it is placed.

#### Position

The placed stamp's origin sits on the cell that holds its code. That cell has no tile of its own; it takes whatever the placed stamp puts on its origin.

The rest of the stamp keeps its shape around the origin. Cells that are neighbors within the stamp are neighbors where it lands, in the same directions, whichever line of the grid the origin falls on.

#### Order

Within a grid:

1. The grid's tile cells form its base.
2. Each placed stamp covers the base where it lands.
3. Placed stamps are applied in the order their codes appear in the file. Where two placements overlap, the later one determines the tile.

Which objects a hex belongs to does not follow this order; see [Objects](#objects).

#### Clipping

A placed stamp's cells may land outside the shape of the grid it is placed in: on null cells, or past the grid's edges. Those cells are discarded, unless the stamp being built has the `noclip` flag, in which case they extend its shape.

### Objects

Each placement of a stamp with the `object` flag is one object. A hex belongs to every object whose placement covers it, including objects placed inside other objects. For example, if both a star system and the planets inside it were objects, a hex of one of those planets could belong to both.

**Membership accumulates.** Where placements overlap, the hex takes its tile from the later placement, as described in [Order](#order), but it still belongs to every object that covered it. A later placement never removes a hex from an earlier object. This allows overlapping regions, where one hex is part of more than one area.

Because a hex's tile and its objects can come from different placements, overlapping objects can be surprising. Maps should generally avoid overlapping objects except where shared hexes are intended.

### The Root

The header's `root` line identifies the root stamp by its code. The root's name has no special meaning to the format; a game may give meaning to names, such as treating a root named `map` as its board. The root has a code like any other stamp.

## Invalid Files

A file is invalid if any of the following is true.

**Structure**

- The first line is not `hexmap` followed by a supported version.
- A line begins with an unknown keyword, or a keyword appears outside the place listed for it in [Lines](#lines).
- A header line appears after a tile or stamp definition.
- A block is not closed with `end`.
- A property is malformed: it has no `=`, or a quoted value is not closed.
- A block sets the same property more than once.
- A setting that takes a single value appears more than once, so that its values would conflict: any header line, or a stamp's `size`, `origin`, `offset`, or `tiles` line.

**Header**

- `code_width` is not a supported width.
- `orientation` or `offset` has a value other than those listed.

**Codes and Names**

- A code is not exactly `code_width` ASCII letters and digits.
- Two definitions share a code.
- A grid contains a code that no tile or stamp defines.
- A name contains characters other than ASCII letters, digits, hyphens, and underscores.
- Two definitions share a name.

**Stamps**

- A stamp has no `size` line or no grid, or its `tiles` line comes before its `size` line.
- A `size` or `origin` value is not a whole number, or a `size` value is less than 1.
- A grid does not have the number of lines and codes per line that `size` requires.
- A stamp has an unknown flag.
- The origin lies outside the grid or on a null cell, or the origin is not given and the center cell is null.
- The `root` line is missing, or its code does not belong to a stamp.
- A stamp contains itself, directly or through other stamps.
- Stamps are nested more than 8 levels deep.

## Example

```
hexmap 1
root M
orientation pointy
offset second
code_width 1

stamp M map
  size 7 4
  tiles
    s s s s s s s
     s s s P s s s
    s s s s s s s
     s s s s s s A
  end
end

tile s space
  property color=#E9E9E9
end

stamp P planet
  size 5 5
  flag object
  tiles
    - g g g -
     g g g g -
    g g g g g
     g g g g -
    - g g g -
  end
end

tile g surface
  property color=#A0D76B
end

stamp A asteroid
  size 1 1
  flag object
  tiles
    r
  end
end

tile r rock
  property color=#6699CC
end
```

The map is space everywhere, with a planet centered on column 3, row 1, and an asteroid at column 6, row 3. The planet's top row falls above row 0, outside the map's shape, so it is clipped. The planet and the asteroid are each one object.

## Open Questions

- Properties for a single placement, such as naming one particular asteroid. A grid cell holds only a code, so these would need a separate way to refer to a placement.
