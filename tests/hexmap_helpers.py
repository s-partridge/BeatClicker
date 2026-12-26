"""Helpers for writing hex map files in tests."""


def make_file(*lines: str) -> str:
    """Join lines into file text. Line N of the file is argument N."""
    return "\n".join(lines) + "\n"


def tile(code: str, name: str, *properties: str) -> list[str]:
    """Lines for a tile, with optional property lines such as "color=#FFFFFF"."""
    return [f"tile {code} {name}", *[f"  property {entry}" for entry in properties], "end"]


def stamp(code: str, name: str, rows: list[str], *settings: str) -> list[str]:
    """
    Lines for a stamp. Its size comes from its rows, which are written as
    pointy-top rows; settings are extra lines such as "flag object".
    """
    width = len(rows[0].split())
    return [
        f"stamp {code} {name}",
        f"  size {width} {len(rows)}",
        *[f"  {setting}" for setting in settings],
        "  tiles",
        *[f"    {row}" for row in rows],
        "  end",
        "end",
    ]


# The example from the map format specification
SPEC_EXAMPLE = make_file(
    "hexmap 1",
    "root M",
    "orientation pointy",
    "offset second",
    "code_width 1",
    *stamp("M", "map", ["s s s s s s s", "s s s P s s s", "s s s s s s s", "s s s s s s A"]),
    *tile("s", "space", "color=#E9E9E9"),
    *stamp("P", "planet", ["- g g g -", "g g g g -", "g g g g g", "g g g g -", "- g g g -"],
           "flag object"),
    *tile("g", "surface", "color=#A0D76B"),
    *stamp("A", "asteroid", ["r"], "flag object"),
    *tile("r", "rock", "color=#6699CC"),
)


def line_of(text: str, content: str, occurrence: int = 1) -> int:
    """Get the 1-based line number of a line, ignoring indentation."""
    seen = 0
    for index, line in enumerate(text.splitlines()):
        if line.strip() == content:
            seen += 1
            if seen == occurrence:
                return index + 1
    raise AssertionError(f"{content!r} not found")
