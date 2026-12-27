"""
Two-dimensional affine transform value type.

An affine transform combines a linear part (rotation, scale, skew, mirroring)
with a translation. Straight lines stay straight and parallel lines stay
parallel. Transforms are combined with the @ operator.

Classes:
    Affine2D: Immutable 2D affine transform
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Iterable

from beatclicker.engine.math.vec2 import Vec2


@dataclass(frozen=True, slots=True)
class Affine2D:
    """
    Immutable 2D affine transform.

    The six components map a point (x, y) to:

        x' = a * x + b * y + tx
        y' = c * x + d * y + ty

    This is the 3x3 matrix [[a, b, tx], [c, d, ty], [0, 0, 1]] applied to
    the column vector (x, y, 1).

    Combining
    =========

    first @ second is the transform that applies second, then first. Chains
    read right to left: (world_to_screen @ local_to_world) takes a local point
    to the screen.

    Rotation
    ========

    Positive angles rotate from +x toward +y. In the engine's world
    convention (x right, y up), positive angles are counterclockwise.

    :ivar a: Linear part, row 1 column 1
    :vartype a: float
    :ivar b: Linear part, row 1 column 2
    :vartype b: float
    :ivar c: Linear part, row 2 column 1
    :vartype c: float
    :ivar d: Linear part, row 2 column 2
    :vartype d: float
    :ivar tx: Translation along x
    :vartype tx: float
    :ivar ty: Translation along y
    :vartype ty: float
    """

    a: float = 1.0
    b: float = 0.0
    c: float = 0.0
    d: float = 1.0
    tx: float = 0.0
    ty: float = 0.0

    @classmethod
    def identity(cls) -> Affine2D:
        """
        Create the transform that leaves every point unchanged.

        :returns: The identity transform
        :rtype: Affine2D
        """
        return cls()

    @classmethod
    def from_translation(cls, offset: Vec2) -> Affine2D:
        """
        Create a transform that moves points by an offset.

        :param offset: Distance to move along each axis
        :type offset: Vec2
        :returns: The translation
        :rtype: Affine2D
        """
        return cls(tx=offset.x, ty=offset.y)

    @classmethod
    def from_rotation(cls, angle: float) -> Affine2D:
        """
        Create a transform that rotates points around the origin.

        :param angle: Rotation in radians; positive rotates from +x toward +y
        :type angle: float
        :returns: The rotation
        :rtype: Affine2D
        """
        cosine = math.cos(angle)
        sine = math.sin(angle)
        return cls(a=cosine, b=-sine, c=sine, d=cosine)

    @classmethod
    def from_scale(cls, scale: Vec2) -> Affine2D:
        """
        Create a transform that scales points away from the origin.

        :param scale: Scale factor along each axis
        :type scale: Vec2
        :returns: The scale
        :rtype: Affine2D
        """
        return cls(a=scale.x, d=scale.y)

    @classmethod
    def compose(cls, translation: Vec2, rotation: float, scale: Vec2) -> Affine2D:
        """
        Create a transform that scales, then rotates, then translates.

        Equivalent to from_translation(translation) @ from_rotation(rotation)
        @ from_scale(scale). This is the standard order for placing an object:
        size it, turn it, then move it into position.

        :param translation: Final offset
        :type translation: Vec2
        :param rotation: Rotation in radians; positive rotates from +x toward +y
        :type rotation: float
        :param scale: Scale factor along each axis
        :type scale: Vec2
        :returns: The combined transform
        :rtype: Affine2D
        """
        # Multiplying the rotation matrix by a diagonal scale matrix on the
        # right scales its first column by scale.x and its second by scale.y
        cosine = math.cos(rotation)
        sine = math.sin(rotation)
        return cls(a=cosine * scale.x, b=-sine * scale.y,
                   c=sine * scale.x, d=cosine * scale.y,
                   tx=translation.x, ty=translation.y)

    @property
    def is_axis_aligned(self) -> bool:
        """
        Get whether horizontal and vertical lines stay horizontal and vertical.

        If so, each output coordinate depends only on the matching input
        coordinate, and rectangles stay rectangles.

        :returns: True if the transform only scales, mirrors, and translates
        :rtype: bool
        """
        return self.b == 0.0 and self.c == 0.0

    def transform_point(self, point: Vec2) -> Vec2:
        """
        Apply this transform to a point, including translation.

        :param point: The point
        :type point: Vec2
        :returns: The transformed point
        :rtype: Vec2
        """
        return Vec2(self.a * point.x + self.b * point.y + self.tx,
                    self.c * point.x + self.d * point.y + self.ty)

    def transform_vector(self, vector: Vec2) -> Vec2:
        """
        Apply this transform to a direction or offset, ignoring translation.

        Moving an object does not change the offset between two of its points,
        so offsets and directions use only the linear part.

        :param vector: The direction or offset
        :type vector: Vec2
        :returns: The transformed vector
        :rtype: Vec2
        """
        return Vec2(self.a * vector.x + self.b * vector.y,
                    self.c * vector.x + self.d * vector.y)

    def transform_points(self, points: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
        """
        Apply this transform to many points at once, including translation.

        Takes and returns plain (x, y) tuples instead of Vec2s. Creating a
        Vec2 and calling a function for every point is too slow for geometry
        that is transformed every frame.

        :param points: The points, as (x, y) tuples
        :type points: Iterable[tuple[float, float]]
        :returns: The transformed points, in the same order
        :rtype: list[tuple[float, float]]
        """
        # Local variables are faster to read than instance variables
        a, b, c, d, tx, ty = self.a, self.b, self.c, self.d, self.tx, self.ty
        return [(a * x + b * y + tx, c * x + d * y + ty) for x, y in points]

    def transform_points_to_pixels(self, points: Iterable[tuple[float, float]]
                                   ) -> list[tuple[float, float]]:
        """
        Apply this transform to many points, rounding down to whole pixels.

        Geometry rounded this way keeps exactly the same shape when the
        transform's translation changes by whole pixels. pygame's own rounding
        does not: it rounds toward zero, so points left of or above the surface
        round the other way.

        :param points: The points, as (x, y) tuples
        :type points: Iterable[tuple[float, float]]
        :returns: The transformed points, in the same order
        :rtype: list[tuple[float, float]]
        """
        a, b, c, d, tx, ty = self.a, self.b, self.c, self.d, self.tx, self.ty
        return [((a * x + b * y + tx) // 1.0, (c * x + d * y + ty) // 1.0) for x, y in points]

    def snap_translation(self) -> Affine2D:
        """
        Get this transform with its translation rounded to whole units.

        :returns: The transform, moved by up to half a unit along each axis
        :rtype: Affine2D
        """
        return replace(self, tx=float(round(self.tx)), ty=float(round(self.ty)))

    def transform_bounds(self, minimum: Vec2, maximum: Vec2) -> tuple[Vec2, Vec2]:
        """
        Get the smallest axis-aligned rectangle containing a transformed rectangle.

        :param minimum: Corner of the rectangle with the smallest x and y
        :type minimum: Vec2
        :param maximum: Corner of the rectangle with the largest x and y
        :type maximum: Vec2
        :returns: (minimum, maximum) corners after the transform
        :rtype: tuple[Vec2, Vec2]
        """
        corners = self.transform_points([(minimum.x, minimum.y), (maximum.x, minimum.y),
                                         (maximum.x, maximum.y), (minimum.x, maximum.y)])
        xs, ys = zip(*corners)
        return Vec2(min(xs), min(ys)), Vec2(max(xs), max(ys))

    def get_determinant(self) -> float:
        """
        Get the determinant of the linear part.

        Its magnitude is the factor by which the transform scales areas. It is
        negative if the transform mirrors, and zero if the transform collapses
        the plane onto a line or point.

        :returns: a * d - b * c
        :rtype: float
        """
        return self.a * self.d - self.b * self.c

    def inverse(self) -> Affine2D:
        """
        Get the transform that undoes this one.

        :returns: The inverse transform
        :rtype: Affine2D
        :raises ValueError: If the determinant is zero, as from a zero scale
        """
        determinant = self.get_determinant()
        if determinant == 0.0:
            raise ValueError("Cannot invert a transform with a zero determinant")

        # The inverse of a 2x2 matrix [[a, b], [c, d]] is
        # [[d, -b], [-c, a]] / determinant. The inverse translation is the
        # original translation, negated and passed through the inverse linear
        # part, so that applying both transforms returns to the start.
        inverse_a = self.d / determinant
        inverse_b = -self.b / determinant
        inverse_c = -self.c / determinant
        inverse_d = self.a / determinant
        return Affine2D(a=inverse_a, b=inverse_b, c=inverse_c, d=inverse_d,
                        tx=-(inverse_a * self.tx + inverse_b * self.ty),
                        ty=-(inverse_c * self.tx + inverse_d * self.ty))

    def __matmul__(self, other: Affine2D) -> Affine2D:
        # Standard 3x3 matrix product with the implicit bottom row (0, 0, 1).
        # other is applied first, so its translation passes through this
        # transform's linear part before this transform's translation is added.
        return Affine2D(
            a=self.a * other.a + self.b * other.c,
            b=self.a * other.b + self.b * other.d,
            c=self.c * other.a + self.d * other.c,
            d=self.c * other.b + self.d * other.d,
            tx=self.a * other.tx + self.b * other.ty + self.tx,
            ty=self.c * other.tx + self.d * other.ty + self.ty,
        )
