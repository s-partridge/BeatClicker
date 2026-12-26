# Hex Map Loading

This document describes how a loader turns a hex map file into a board. What a file means is defined in `map-format.md` and is not repeated here. Any procedure that produces the same result is a correct loader.

Loading has four stages:

1. **Read** the file into definitions.
2. **Validate** the definitions.
3. **Build** the root stamp into a board.
4. **Produce** the output.

## Reading the File

Reading turns the file's text into a header and a set of definitions. It checks that each line is well formed, but not how definitions refer to each other; that is part of validation.

### Lines

Read the file as UTF-8, one line at a time. For each line:

1. **Remove the comment.** Find the first `;` that is not inside a quoted value, and discard it and everything after it.
2. **Split into tokens** on whitespace. Whitespace inside a quoted value does not split, so `property name="Kepler's Rock"` is two tokens.
3. **Skip** the line if no tokens remain.

The first token is the keyword, except on grid lines (see [Grids](#grids)).

### State

The reader is always in one of five states, which determine which keywords are allowed:

| State | Entered by | Allowed keywords | Left by |
|---|---|---|---|
| Start | Beginning of file | `hexmap` | `hexmap` |
| Header | `hexmap` | `root`, `orientation`, `offset`, `code_width`, `tile`, `stamp` | The first `tile` or `stamp` |
| Top level | The first definition, or the `end` of a block | `tile`, `stamp` | `tile` or `stamp` |
| Tile block | `tile` | `property`, `end` | `end` |
| Stamp block | `stamp` | `size`, `origin`, `offset`, `flag`, `property`, `tiles`, `end` | `end` |

Grid lines inside a stamp block are read separately; see [Grids](#grids).

A keyword not allowed in the current state makes the file invalid.

### Header

When the header ends, apply defaults to any setting that was not given: `orientation pointy`, `offset second`, `code_width 1`. `root` has no default.

### Definitions

Each `tile` and `stamp` line starts a new definition with its code and name. The lines that follow, up to the block's `end`, fill it in:

- `size`, `origin`, `offset`: record the values. A stamp without its own `offset` uses the header's.
- `flag`: add the flag to the definition's flags.
- `property`: split the token after the keyword at the first `=` into a name and a value, and remove the quotes from a quoted value, replacing `\"` with `"` and `\\` with `\`.

### Grids

`tiles` begins a stamp's grid. The stamp's `size` must already have been read, because it determines the grid's dimensions:

- Pointy-top: `HEIGHT` lines of `WIDTH` codes.
- Flat-top: `WIDTH` lines of `HEIGHT` codes.

Read exactly that many lines as grid lines, without treating any part of them as a keyword. For each grid line:

1. Remove all whitespace. Spacing between codes has no meaning, so it plays no part in reading them.
2. Check the length. Every code, including null, is exactly `code_width` characters, so the remaining characters must number exactly the codes per line times `code_width`.
3. Split the characters into consecutive groups of `code_width`. Each group is a code, or null if it is all hyphens.

The next line must be `end`, which ends the grid; the stamp block's own `end` follows.

Store the grid by `[col, row]`, converting from line order for flat-top grids, where each line is a column.

## Building a Stamp

Building a stamp turns its grid, and the grids of every stamp placed in it, into cells holding only tiles. Building the root produces the board.

### Cells

A built stamp is a set of cells, each at a position `[col, row]` in the stamp's own grid coordinates. Positions may fall outside the grid when stamps placed in it extend past its edges. Each cell holds:

- one **tile**, and
- a set of **memberships**: the objects the cell belongs to.

### Procedure

To build a stamp:

1. **Base.** For each grid cell holding a tile code, create a cell with that tile and no memberships. Null cells and cells holding stamp codes create nothing yet.
2. **Placements.** For each grid cell holding a stamp code, in the order the codes appear in the file:
   1. Build the placed stamp, by this same procedure.
   2. Position its cells so its origin lands on the cell holding its code. See [Positioning](#positioning).
   3. Write each positioned cell into the result. If a cell already exists at that position, replace its tile, and add the new cell's memberships to the ones it already has. Otherwise, add the cell.
3. **Clip.** Unless the stamp has the `noclip` flag, discard every cell outside the stamp's shape: the positions in its grid that are not null.
4. **Objects.** If the stamp has the `object` flag, create a new object and add it to the memberships of every remaining cell. See [Objects](#objects).

The cell holding a stamp code never gets a base tile in step 1. The placed stamp's origin is never null, so step 2 always fills that cell.

### Building Per Placement

Each placement builds its stamp separately. A stamp placed twice is built twice, and if it is an object stamp, each build creates its own object. A loader that reuses one built copy of a stamp for several placements must still create a separate object for each placement.

### The Board

Building the root produces the board: the root's cells, in the root's grid coordinates. Each cell's tile is the tile on that hex, and its memberships are the objects the hex belongs to.

## Positioning

Positioning moves a built stamp's cells so that its origin lands on a target cell in the grid it is placed in, without changing its shape.

### Why Offset Coordinates Cannot Be Added

In offset coordinates, alternate lines are shifted by half a hex, so the column difference between two neighbors depends on which line they are on. With `offset second` on a pointy-top grid, the hex up and to the right of `[c, r]` is `[c, r - 1]` when row `r` is unshifted, but `[c + 1, r - 1]` when row `r` is shifted.

Adding a stamp's cell offsets directly to the target therefore works only when the origin and the target fall on lines with the same shift. Otherwise every line an odd distance from the origin lands one full hex sideways: each such line is shifted one way relative to the origin's line in the stamp, and the opposite way relative to the target's line in the grid it is placed in, so the two half-hex shifts add instead of cancelling. Lines an even distance from the origin land correctly. The result is a skewed shape.

Axial coordinates `(q, r)` have no shifted lines: the difference between two neighbors is the same everywhere. Positioning is done in axial coordinates.

### Steps

To position a built stamp so its origin lands on target cell `T`:

1. Convert the stamp's origin to axial, using the placed stamp's offset: `O`.
2. For each of the stamp's cells, convert its position to axial using the placed stamp's offset, and subtract `O`, giving the cell's offset from the origin.
3. Convert `T` to axial, using the offset of the grid it is placed in.
4. Add each cell's offset to `T`, and convert the result back to offset coordinates, again using the offset of the grid it is placed in. That is the cell's position in that grid.

The placed stamp and the grid it is placed in may use different offsets. Converting each side with its own offset is what lets them combine. Orientation is the same for every grid in a file.

### Formulas

In these formulas, `//` is floor division and `&` is bitwise AND on two's-complement integers, so negative positions, which occur when cells extend past a grid's edges, convert correctly.

Pointy-top grids:

```
offset to axial:
    offset second:  q = col - (row - (row & 1)) // 2
    offset first:   q = col - (row + (row & 1)) // 2
                    r = row

axial to offset:
    offset second:  col = q + (r - (r & 1)) // 2
    offset first:   col = q + (r + (r & 1)) // 2
                    row = r
```

Flat-top grids swap the roles of columns and rows:

```
offset to axial:
    offset second:  r = row - (col - (col & 1)) // 2
    offset first:   r = row - (col + (col & 1)) // 2
                    q = col

axial to offset:
    offset second:  row = r + (q - (q & 1)) // 2
    offset first:   row = r + (q + (q & 1)) // 2
                    col = q
```

## Objects

### Creating Objects

Step 4 of the [procedure](#procedure) creates one object each time an object stamp is built, which is once per placement. Each object records:

- a **number**, unique within the load, assigned in the order objects are created;
- its **stamp**, the definition it was built from;
- its **position**, where its origin lies.

### Tracking Position

When an object is created, its position is the origin of the stamp being built, in that stamp's grid coordinates. That stamp is then positioned into the grid it was placed in, and that grid's stamp may itself be positioned into another, up to the root.

A built stamp therefore carries a list of the objects created within it, each with its position in the built stamp's coordinates. Whenever the built stamp is positioned, each object's position is converted by the same steps as its cells. Once the root is built, every object's position is in the root's coordinates.

### Memberships

An object is added to cells' memberships in step 4 of the procedure, and memberships are only ever added to, never removed:

- When a placed stamp's cell is written over an existing cell, the existing cell keeps its memberships and gains the new cell's.
- When an object stamp contains another object stamp, the inner object is added when the inner stamp is built, and the outer object is added later, when the outer stamp is built. A cell of the inner stamp ends up belonging to both.

### Hexes

Once the root is built, an object's hexes are the board cells whose memberships include it.

An object can end up with no hexes, if clipping discards every cell it covered. Such an object is dropped from the output: it has no presence on the board.

## Validation

Every rule in the format's list of invalid files is checked at one of three points. The loader stops at the first problem and reports it, with the line number where the rule concerns a particular line.

### While Reading

Rules about individual lines are checked as each line is read:

- the first line, and keywords allowed in the current [state](#state);
- header values;
- the form of codes, names, and properties, and repeated properties;
- repeated header lines, and repeated `size`, `origin`, `offset`, or `tiles` lines in a stamp;
- `size` before `tiles`, and `size` and `origin` values;
- unknown flags;
- grid line counts and lengths;
- blocks closed with `end`.

### After Reading

Rules about how definitions relate to each other are checked once the whole file has been read:

- codes and names unique across all definitions;
- the `root` line present, and its code belonging to a stamp;
- every code in every grid defined;
- every origin inside its grid and not on a null cell, and an explicit origin wherever the center cell is null.

### Cycles and Depth

The format forbids any stamp from containing itself, and any nesting deeper than 8 levels, whether or not the stamp is ever placed. Both are therefore checked over every stamp, after the rules above and before building.

Treat the stamps as a graph, in which each stamp points to the stamps whose codes appear in its grid. Then:

- **Cycles.** Walk the graph depth first, keeping the chain of stamps on the current path. If a stamp's code leads to a stamp already in the chain, the file contains a cycle. Report the chain from that stamp's first appearance to its repeat, such as `cluster → planet → cluster`.
- **Depth.** A stamp that places no stamps has depth 1. Any other stamp has a depth one greater than the deepest stamp it places. If any stamp's depth is greater than 8, the file is invalid.

Building can then assume that no stamp contains itself and that recursion is at most 8 levels deep.

## Output

A successful load produces four things.

### Settings

- The file's **orientation**.
- The **root's offset**. Board positions are in the root's grid coordinates, so the orientation and the root's offset are what a game needs to interpret them.

### Definitions

Every definition as read:

- **Tiles**: code, name, and properties.
- **Stamps**: code, name, size, origin, offset, flags, properties, and grid.

### Board

One entry per hex, keyed by its position in the root's grid coordinates, holding:

- the hex's **tile**, and
- the **numbers of the objects** it belongs to, if any.

If the root has the `noclip` flag, the board may include positions outside the root's grid.

### Objects

One entry per object with at least one hex, holding:

- its **number**;
- its **stamp**;
- its **position**: where its origin lies, in the root's grid coordinates;
- its **hexes**: the board positions that belong to it, sorted by row, then by column.

Stamps placed without the `object` flag leave nothing in the output beyond the tiles they contributed to the board.
