# Hex Coordinates

How the engine addresses hexes, and why it uses more than one coordinate system. The code lives in `src/beatclicker/engine/hex/`.

## Summary

| System | Values | Used for | Code |
|---|---|---|---|
| Offset | `(col, row)` | Storage, map files, display | `OffsetConvention` |
| Axial | `(q, r)` | All geometry; the engine's working coordinates | `HexCoord` |
| Cube | `(q, r, s)` | Formulas that need all three axes | `HexCoord.s` |
| World points | `(x, y)` | Positions in world units for drawing and picking | `HexLayout` |

Offset coordinates are easy to store and read. Axial coordinates are easy to compute with. The engine stores and accepts offset coordinates and converts to axial for any geometric operation.

The diagrams below show grids as they are displayed and stored: row 0 at the top, rows increasing downward, as in a map file. Directions such as "upper right" and "clockwise" refer to the grid as displayed. The diagrams use pointy-top hexes; flat-top grids work the same way, turned 90 degrees. See [Flat-Top Grids](#flat-top-grids).

## Offset Coordinates

Offset coordinates number hexes by column and row, like a spreadsheet. On a pointy-top grid, alternate rows are shifted right by half a hex, so the rows zigzag:

```
(0,0) (1,0) (2,0) (3,0)
   (0,1) (1,1) (2,1) (3,1)
(0,2) (1,2) (2,2) (3,2)
   (0,3) (1,3) (2,3) (3,3)
```

A rectangular block of coordinates is a rectangle on screen, which makes offset coordinates a natural fit for map files.

The drawback is that neighbors depend on the row. From an unshifted row, the hex to the upper right is `(col, row - 1)`. From a shifted row, it is `(col + 1, row - 1)`. Every geometric operation in offset coordinates needs separate rules for shifted and unshifted lines, and adding offsets directly gives wrong results on alternate rows.

Which rows are shifted is described by an `OffsetConvention`: the grid's orientation, and whether odd or even lines are shifted.

## Axial Coordinates

Axial coordinates are ordinary two-axis coordinates with the axes 60 degrees apart instead of 90. Think of graph paper with the vertical lines pushed over so they lean diagonally. Every row is shifted half a hex further right than the one above it, instead of alternating:

```
(0,0) (1,0) (2,0) (3,0)
   (0,1) (1,1) (2,1) (3,1)
      (0,2) (1,2) (2,2) (3,2)
         (0,3) (1,3) (2,3) (3,3)
```

- **q** counts across. Moving right adds 1 to q.
- **r** counts rows. Moving down and to the right adds 1 to r.

A rectangular block of axial coordinates is a slanted parallelogram on screen. In exchange, every hex has the same neighbor offsets, and geometry needs no special cases.

## Cube Coordinates: The Third Axis

A square grid has two families of straight lines: rows and columns. A hex grid has three: rows and two families of diagonals. Each cube coordinate numbers one family:

| Value | Lines with a constant value (pointy-top) |
|---|---|
| r | Horizontal rows |
| q | Diagonals running down and to the right |
| s | Diagonals running down and to the left |

Here is the axial grid above, labeled with each hex's s value. Hexes with the same s form straight lines running down and to the left:

```
 0  -1  -2  -3
  -1  -2  -3  -4
    -2  -3  -4  -5
      -3  -4  -5  -6
```

Every hex lies where one line from each family crosses. Any two of those lines already identify a single hex, so the third value is always determined by the other two. The values are defined so that:

```
q + r + s = 0
```

so `s = -q - r`. Storing s would be redundant, so the engine stores only q and r, which is why the system is called axial: it keeps two of the three cube axes. `HexCoord.s` computes s when a formula needs it.

### Why the Third Axis Matters

With all three values, every direction on the grid is treated the same way. With only two, the third direction looks like a combination of the other two (one step left plus one step down-right), and formulas need extra terms to account for it.

**Movement.** Each of the six moves adds 1 to one value, subtracts 1 from another, and leaves the third unchanged:

| Direction | Index | Change in (q, r, s) | Unchanged |
|---|---|---|---|
| Right | 0 | (+1, 0, -1) | r |
| Lower right | 1 | (0, +1, -1) | q |
| Lower left | 2 | (-1, +1, 0) | s |
| Left | 3 | (-1, 0, +1) | r |
| Upper left | 4 | (0, -1, +1) | q |
| Upper right | 5 | (+1, -1, 0) | s |

Direction indices run clockwise, matching `HEX_DIRECTIONS`. Direction 0 is "+q", the direction in which q increases and r stays the same.

**Distance.** The number of steps between two hexes is half the total change across all three values:

```
distance = (|dq| + |dr| + |ds|) / 2
```

Each step changes exactly two values by 1, so halving the total counts the steps.

**Rotation.** Rotating 60 degrees clockwise around the origin maps `(q, r, s)` to `(-r, -s, -q)`. Turning the grid relabels which family of lines is which, which can only be expressed with all three values. Rotation around another center subtracts the center first and adds it back after.

Positive hex rotation is clockwise, while positive world rotation (`Affine2D`, `TransformComponent`) is counterclockwise. The difference comes from grid rows running opposite to world y; see [World Points](#world-points). To turn a piece's world rotation to match a hex rotation of n steps, rotate it by -n × 60 degrees.

**Rounding.** A point between hex centers has fractional coordinates. Rounding q and r separately can land on the wrong hex. Rounding all three, then recomputing whichever had the largest rounding error from the other two, always finds the nearest hex. This is `HexCoord.from_fractional`.

## Converting Between Offset and Axial

For a pointy-top grid where odd rows are shifted:

```
q = col - (row - (row & 1)) // 2
r = row
```

The subtraction removes the slant: each row of axial coordinates is shifted half a hex further than the last, while each row of offset coordinates is shifted at most half a hex. The `& 1` term handles the alternation. Where even rows are shifted, the sign inside the parentheses changes. Flat-top grids swap the roles of columns and rows.

`OffsetConvention.to_axial` and `OffsetConvention.from_axial` implement all four cases. `OffsetConvention.from_shifted_line` builds a convention from a single known line, such as the first row of a map placed at an arbitrary origin.

## World Points

`HexLayout` places a grid in the world. It gives the world position of any hex's center and corners, and finds the hex at any world position.

The grid and the world use different conventions, each suited to its purpose:

- **Grids** follow reading order, like a page or a spreadsheet: row 0 is at the top, and rows increase downward. A row number is a position in a sequence, not a height.
- **The world** follows the engine's convention: x increases to the right and y increases upward, so a higher position has a higher value. Positive rotation is counterclockwise.

`HexLayout` converts between the two, so a grid appears in the world the way it is stored: each successive row has a smaller y. Its internal coefficients are in grid space, matching the standard references, and it negates y where grid space meets the world.

Points are in world units, not pixels. A layout has:

- **orientation**: pointy-top or flat-top.
- **size**: the distance from a hex's center to its corners, along x and y. Different x and y sizes stretch or squash the hexes.
- **origin**: the world point at the center of hex `(0, 0)`.

Converting world units to screen pixels is the camera's job, so anything drawn in world units scales with the view. Screens count pixels downward, so the camera negates y again. A grid therefore appears on screen exactly as it is stored.

## Flat-Top Grids

A flat-top grid is a pointy-top grid turned 90 degrees. Columns are straight instead of rows, and alternate columns are shifted down instead of right. In axial coordinates:

| Value | Lines with a constant value (flat-top) |
|---|---|
| q | Vertical columns |
| r | Diagonals running down and to the right |
| s | Diagonals running up and to the right |

Directions, still clockwise from +q:

| Index | Direction |
|---|---|
| 0 | Lower right |
| 1 | Down |
| 2 | Lower left |
| 3 | Upper left |
| 4 | Up |
| 5 | Upper right |

The cube relationship, distance, rotation, and rounding are identical. Only the offset conversion and the layout differ, and `OffsetConvention` and `HexLayout` handle both orientations.

## Further Reading

The engine's hex math follows the conventions in Red Blob Games' guide to hexagonal grids, the standard reference on the subject.
