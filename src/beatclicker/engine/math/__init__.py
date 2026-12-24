"""
Engine math types.

Pure value types with no engine lifecycle and no dependency on pygame.

Classes:
    Vec2: Immutable 2D vector
    Affine2D: Immutable 2D affine transform
"""

from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2

__all__ = [
    "Affine2D",
    "Vec2",
]
