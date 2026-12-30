"""Tests for SpriteDrawComponent."""

import math

import pygame
import pytest

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.components.sprite_draw_component import SpriteDrawComponent
from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math import Vec2
from beatclicker.engine.sprite import Sprite

SIZE = 100
RED = (255, 0, 0)
BLUE = (0, 0, 255)
BLACK = (0, 0, 0)

# 4 units wide and 1 unit tall
BAR = [Vec2(-2.0, -0.5), Vec2(2.0, -0.5), Vec2(2.0, 0.5), Vec2(-2.0, 0.5)]


def make_camera() -> CameraComponent:
    """Create a camera with 10 pixels per unit, and the origin in the middle."""
    return CameraComponent(zoom=10.0, viewport_size=Vec2(SIZE, SIZE))


def draw(transform: TransformComponent, **settings) -> pygame.Surface:
    """Draw a red bar."""
    surface = pygame.Surface((SIZE, SIZE))
    drawing = SpriteDrawComponent(transform, Sprite.from_polygon(BAR), RED, **settings)
    drawing.draw(surface, make_camera().world_to_screen)
    return surface


def get_color(surface: pygame.Surface, x: int, y: int) -> tuple[int, int, int]:
    """Get a pixel's color, without the rounding error that scaling an image causes."""
    red, green, blue = (round(value / 5) * 5 for value in surface.get_at((x, y))[:3])
    return red, green, blue


def get_row(surface: pygame.Surface) -> dict[int, tuple[int, int, int]]:
    """Get the color of every pixel across the middle that is not black, by x."""
    colors = {x: get_color(surface, x, 50) for x in range(SIZE)}
    return {x: color for x, color in colors.items() if color != BLACK}


def test_draws_the_sprite_at_its_size() -> None:
    assert get_row(draw(TransformComponent())) == {x: RED for x in range(30, 70)}


def test_moves_and_scales_with_its_owner() -> None:
    """World y goes up, and screen y goes down."""
    surface = draw(TransformComponent(Vec2(1.0, 2.0), scale=Vec2(0.5, 0.5)))
    assert get_color(surface, 60, 30) == RED
    assert get_color(surface, 60, 50) == BLACK
    assert get_color(surface, 75, 30) == BLACK


def test_turns_with_its_owner_counterclockwise() -> None:
    """Turned an eighth of the way, a bar goes from the lower left to the upper right."""
    surface = draw(TransformComponent(rotation=math.pi / 4.0))
    assert get_color(surface, 60, 40) == RED
    assert get_color(surface, 40, 60) == RED
    assert get_color(surface, 40, 40) == BLACK


def test_sprite_that_is_off_center_turns_around_the_origin() -> None:
    surface = pygame.Surface((SIZE, SIZE))
    above = [Vec2(-0.5, 2.0), Vec2(0.5, 2.0), Vec2(0.5, 4.0), Vec2(-0.5, 4.0)]
    drawing = SpriteDrawComponent(TransformComponent(rotation=math.pi / 2.0),
                                  Sprite.from_polygon(above), RED)
    drawing.draw(surface, make_camera().world_to_screen)
    assert get_color(surface, 20, 50) == RED
    assert get_color(surface, 50, 20) == BLACK


def test_outline_keeps_its_width_at_any_scale() -> None:
    for scale, fill_width in [(1.0, 40), (0.5, 20)]:
        surface = draw(TransformComponent(scale=Vec2(scale, scale)),
                       outline_color=BLUE, outline_width=2)
        assert list(get_row(surface).values()) == [BLUE] * 2 + [RED] * fill_width + [BLUE] * 2


def test_color_and_outline_can_be_replaced() -> None:
    drawing = SpriteDrawComponent(TransformComponent(), Sprite.from_polygon(BAR), RED)
    before = drawing.appearance
    drawing.color = BLUE
    after_color = drawing.appearance
    drawing.set_outline(RED, 2)
    assert len({before, after_color, drawing.appearance}) == 3
    surface = pygame.Surface((SIZE, SIZE))
    drawing.draw(surface, make_camera().world_to_screen)
    assert get_color(surface, 50, 50) == BLUE
    assert get_color(surface, 29, 50) == RED


@pytest.mark.parametrize("x, is_drawn", [(6.9, True), (50.0, False)])
def test_makes_no_image_while_off_screen(x: float, is_drawn: bool,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """The right edge of the screen is at 5, so at 6.9 the bar's end still shows."""
    made = []
    get_image = Sprite.get_image

    def count_image(sprite: Sprite, *arguments) -> pygame.Surface:
        made.append(arguments)
        return get_image(sprite, *arguments)

    monkeypatch.setattr(Sprite, "get_image", count_image)
    surface = draw(TransformComponent(Vec2(x, 0.0)), outline_color=BLUE)
    assert bool(made) == is_drawn
    assert bool(get_row(surface)) == is_drawn
