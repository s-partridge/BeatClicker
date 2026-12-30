"""Tests for Sprite."""

import pygame
import pytest

from beatclicker.engine.math import Vec2
from beatclicker.engine.sprite import MAX_FINISHED_IMAGES, Sprite

WHITE = (255, 255, 255)
GRAY = (128, 128, 128)
BLACK = (0, 0, 0)
ORANGE = (255, 128, 0)
BLUE = (0, 0, 255)

# Slanted sides, and a notch at the bottom
ARROW = [Vec2(0.0, 0.5), Vec2(0.3, -0.35), Vec2(0.0, -0.15), Vec2(-0.3, -0.35)]


def make_block(color: tuple[int, int, int], margin: int = 0) -> Sprite:
    """Create a sprite of a solid 40-pixel square with a transparent margin."""
    side = 40 + 2 * margin
    image = pygame.Surface((side, side), pygame.SRCALPHA, 32)
    image.fill(color, (margin, margin, 40, 40))
    return Sprite(image, Vec2(1.0, 1.0))


# --- Tinting ---

@pytest.mark.parametrize("original, expected", [
    (WHITE, ORANGE),
    (BLACK, BLACK),
    (GRAY, (128, 64, 0)),
])
def test_tint_multiplies_the_colors(original: tuple[int, int, int],
                                    expected: tuple[int, int, int]) -> None:
    image = make_block(original).get_image((10, 10), color=ORANGE)
    assert image.get_at((5, 5))[:3] == pytest.approx(expected, abs=1)
    assert image.get_at((5, 5)).a == 255


def test_tinting_does_not_change_the_original() -> None:
    sprite = make_block(WHITE)
    sprite.get_image((10, 10), color=BLUE)
    assert sprite.get_image((10, 10)).get_at((5, 5)) == (*WHITE, 255)


def test_edges_are_not_darkened_by_transparent_pixels() -> None:
    """Transparent pixels are black, which must not mix into a white image."""
    image = make_block(WHITE, margin=3).get_image((9, 9))
    surface = pygame.Surface((9, 9))
    surface.fill(WHITE)
    surface.blit(image, (0, 0), special_flags=pygame.BLEND_PREMULTIPLIED)
    alphas = {image.get_at((x, 4)).a for x in range(9)}
    assert any(0 < alpha < 255 for alpha in alphas)
    for x in range(9):
        assert surface.get_at((x, 4))[:3] == pytest.approx(WHITE, abs=2)


# --- Outlines ---

@pytest.mark.parametrize("width", [1, 2, 3])
def test_outline_goes_around_the_outside(width: int) -> None:
    image = make_block(WHITE).get_image((10, 10), outline_color=BLUE, outline_width=width)
    assert image.get_size() == (10 + 2 * width, 10 + 2 * width)
    middle = 5 + width
    row = [image.get_at((x, middle))[:3] for x in range(image.get_width())]
    assert row == [BLUE] * width + [WHITE] * 10 + [BLUE] * width


def test_outline_follows_the_shape_and_not_the_image() -> None:
    """The 60-pixel image has a 10-pixel margin on each side, which is drawn at half size."""
    image = make_block(WHITE, margin=10).get_image((30, 30), outline_color=BLUE)
    row = [image.get_at((x, 16)) for x in range(32)]
    assert row[4].a == 0
    assert row[5][:3] == BLUE
    assert row[6][:3] == WHITE


@pytest.mark.parametrize("angle", [0, 23, 75, 166])
@pytest.mark.parametrize("width", [1, 2, 3])
@pytest.mark.parametrize("size", [(6, 8), (35, 50)])
def test_nothing_reaches_past_the_outline(size: tuple[int, int], width: int, angle: int) -> None:
    """Every pixel beside a transparent one is part of the outline."""
    image = Sprite.from_polygon(ARROW).get_image(size, angle, ORANGE, BLUE, width)
    image_width, image_height = image.get_size()
    drawn = [(x, y) for x in range(image_width) for y in range(image_height)
             if image.get_at((x, y)).a > 0]
    assert drawn
    for x, y in drawn:
        for beside in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]:
            is_inside = 0 <= beside[0] < image_width and 0 <= beside[1] < image_height
            if not is_inside or image.get_at(beside).a == 0:
                assert image.get_at((x, y))[:3] == BLUE


# --- Painting ---

def test_painted_sprite_covers_the_polygon() -> None:
    sprite = Sprite.from_polygon(ARROW)
    assert (sprite.size.x, sprite.size.y) == pytest.approx((0.6, 0.85))
    assert (sprite.center.x, sprite.center.y) == pytest.approx((0.0, 0.075))
    image = sprite.get_image((60, 85))
    assert image.get_at((30, 40)).a == pytest.approx(255, abs=3)  # Scaling rounds down
    assert image.get_at((2, 2)).a == 0
    assert image.get_at((30, 83)).a == 0  # The notch


@pytest.mark.parametrize("points", [ARROW[:2], [Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(2.0, 0.0)]])
def test_polygon_must_have_an_area(points: list[Vec2]) -> None:
    with pytest.raises(ValueError):
        Sprite.from_polygon(points)


def test_size_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Sprite(pygame.Surface((4, 4)), Vec2(1.0, 0.0))


# --- Scaling ---

@pytest.mark.parametrize("size, expected", [
    ((4, 4), (16, 16)), ((9, 9), (32, 32)), ((8, 60), (128, 128)), ((100, 100), (256, 256)),
    ((300, 300), (256, 256))])
def test_shrinks_the_smallest_copy_that_is_at_least_twice_as_large(
        size: tuple[int, int], expected: tuple[int, int]) -> None:
    sprite = Sprite(pygame.Surface((256, 256)), Vec2(1.0, 1.0))
    assert sprite._find_level(size).get_size() == expected
    assert sprite.get_image(size).get_size() == size


@pytest.mark.parametrize("side", [7, 20, 50, 90])
def test_small_images_stay_solid(side: int) -> None:
    """Halving the original repeatedly must not make it translucent or darker."""
    image = pygame.Surface((512, 512), pygame.SRCALPHA, 32)
    image.fill(WHITE)
    middle = Sprite(image, Vec2(1.0, 1.0)).get_image((side, side)).get_at((side // 2, side // 2))
    assert tuple(middle) == pytest.approx((255, 255, 255, 255), abs=3)


# --- Keeping images ---

def test_same_request_gets_the_same_image() -> None:
    sprite = make_block(WHITE)
    image = sprite.get_image((10, 10), color=ORANGE, outline_color=BLUE)
    assert sprite.get_image((10, 10), color=ORANGE, outline_color=BLUE) is image
    assert sprite.get_image((11, 11), color=ORANGE, outline_color=BLUE) is not image


def test_least_recently_used_images_are_dropped() -> None:
    sprite = make_block(WHITE)
    used_again, not_used_again = sprite.get_image((1, 1)), sprite.get_image((2, 2))
    for side in range(3, MAX_FINISHED_IMAGES + 2):
        sprite.get_image((side, side))
        assert sprite.get_image((1, 1)) is used_again
    assert sprite.get_image((2, 2)) is not not_used_again
