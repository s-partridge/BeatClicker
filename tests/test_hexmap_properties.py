"""Tests for interpreting hex map properties."""

import pytest

from beatclicker.engine.hexmap import parse_color, parse_image_width


@pytest.mark.parametrize("value, expected", [
    ("#000000", (0, 0, 0)),
    ("#FFFFFF", (255, 255, 255)),
    ("#E9E9E9", (233, 233, 233)),
    ("#a0d76b", (160, 215, 107)),
    ("#6699Cc", (102, 153, 204)),
])
def test_parse_color(value: str, expected: tuple[int, int, int]) -> None:
    assert parse_color(value) == expected


@pytest.mark.parametrize("value", ["E9E9E9", "#E9E9E", "#E9E9E9E", "#GGGGGG", "", "#"])
def test_malformed_color(value: str) -> None:
    with pytest.raises(ValueError):
        parse_color(value)


@pytest.mark.parametrize("value, expected", [("20", 20.0), ("2.5", 2.5), ("0.25", 0.25)])
def test_parse_image_width(value: str, expected: float) -> None:
    assert parse_image_width(value) == expected


@pytest.mark.parametrize("value", ["", "0", "0.0", "-3", "+3", "wide", "1e3", "nan", "inf", ".5",
                                   "5.", "1 2"])
def test_malformed_image_width(value: str) -> None:
    with pytest.raises(ValueError):
        parse_image_width(value)
