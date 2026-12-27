"""
Interpretation of properties whose meanings the hex map format defines.

Property values are stored as text. These functions convert the ones the
format defines into usable values.

Functions:
    parse_color: Convert a color property value to an RGB tuple
    parse_image_width: Convert an image_width property value to a number
"""

import re
import string

# An RGB color with components from 0 to 255
Color = tuple[int, int, int]


def parse_color(value: str) -> Color:
    """
    Convert a color property value, written #RRGGBB, to an RGB tuple.

    The hexadecimal digits may be upper or lower case.

    :param value: The property value
    :type value: str
    :returns: (red, green, blue), each from 0 to 255
    :rtype: tuple[int, int, int]
    :raises ValueError: If the value is not # followed by six hexadecimal digits
    """
    digits = value[1:]
    if not value.startswith("#") or len(digits) != 6 or not set(digits) <= set(string.hexdigits):
        raise ValueError(f"Color {value!r} must be # followed by six hexadecimal digits")
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def parse_image_width(value: str) -> float:
    """
    Convert an image_width property value to a number.

    :param value: The property value: a number greater than 0, written with
                  digits and at most one decimal point
    :type value: str
    :returns: The image's width, in hex widths
    :rtype: float
    :raises ValueError: If the value is not such a number
    """
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", value) or float(value) == 0.0:
        raise ValueError(f"Image width {value!r} must be a number greater than 0")
    return float(value)
