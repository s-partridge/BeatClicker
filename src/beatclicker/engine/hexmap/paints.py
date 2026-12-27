"""
Turning a hex map's tile properties into what its hexes are filled with.

This is separate from loading a map, which reads properties as text and opens
no other files.

Functions:
    load_tile_paints: Get what each tile's hexes are filled with
"""

import pygame

from beatclicker.engine.asset_folders import AssetFolders
from beatclicker.engine.hex.hex_coord import HexCoord
from beatclicker.engine.hex.layout import HexLayout
from beatclicker.engine.hexmap.definitions import TileDefinition
from beatclicker.engine.hexmap.hexmap import HexMap
from beatclicker.engine.hexmap.properties import Color, parse_color, parse_image_width
from beatclicker.engine.repeating_texture import RepeatingTexture


def load_tile_paints(hexmap: HexMap, assets: AssetFolders,
                     layout: HexLayout) -> dict[str, Color | RepeatingTexture | None]:
    """
    Get what each tile's hexes are filled with, loading any images.

    A tile with an image and an image_width is filled with a repeating texture.
    Any other tile is filled with its color, or has no fill if it has none.

    TODO: An image without image_width should be drawn once in each hex. Until
    then, such a tile uses its color.

    :param hexmap: The map
    :type hexmap: HexMap
    :param assets: Where to find images
    :type assets: AssetFolders
    :param layout: The layout the map will be drawn with, which sets the size
                   of a hex
    :type layout: HexLayout
    :returns: Each tile's fill, or None, by the tile's code
    :rtype: dict[str, tuple[int, int, int] or RepeatingTexture or None]
    :raises ValueError: If a property has an invalid value
    :raises FileNotFoundError: If an image is not in any asset folder
    :raises pygame.error: If an image cannot be read
    """
    corner_xs = [corner.x for corner in layout.get_corners(HexCoord(0, 0))]
    hex_width = max(corner_xs) - min(corner_xs)
    return {code: _load_paint(tile, assets, hex_width) for code, tile in hexmap.tiles.items()}


def _load_paint(tile: TileDefinition, assets: AssetFolders,
                hex_width: float) -> Color | RepeatingTexture | None:
    """
    Get what one tile's hexes are filled with.

    :param tile: The tile
    :type tile: TileDefinition
    :param assets: Where to find images
    :type assets: AssetFolders
    :param hex_width: Width of a hex, in the layout's units
    :type hex_width: float
    :returns: The fill, or None if the tile has none
    :rtype: tuple[int, int, int] or RepeatingTexture or None
    """
    properties = tile.properties
    if "image" in properties and "image_width" in properties:
        image = pygame.image.load(assets.find(properties["image"]))
        return RepeatingTexture(image, parse_image_width(properties["image_width"]) * hex_width)
    if "color" in properties:
        return parse_color(properties["color"])
    return None
