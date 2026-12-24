"""
Two-dimensional vector value type.

Classes:
    Vec2: Immutable 2D vector used for points, offsets, directions, and scales
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Vec2:
    """
    Immutable 2D vector.

    Used for points, offsets, directions, and per-axis scales. Supports
    addition, subtraction, and negation with other Vec2s, and multiplication
    and division by a scalar. All operations return new Vec2s.

    :ivar x: X component
    :vartype x: float
    :ivar y: Y component
    :vartype y: float
    """

    x: float = 0.0
    y: float = 0.0

    def dot(self, other: Vec2) -> float:
        """
        Get the dot product with another vector.

        :param other: The other vector
        :type other: Vec2
        :returns: x1 * x2 + y1 * y2
        :rtype: float
        """
        return self.x * other.x + self.y * other.y

    def cross(self, other: Vec2) -> float:
        """
        Get the 2D cross product with another vector.

        The result is the z component of the 3D cross product. It is positive
        when other is clockwise from this vector as displayed with y
        increasing downward.

        :param other: The other vector
        :type other: Vec2
        :returns: x1 * y2 - y1 * x2
        :rtype: float
        """
        return self.x * other.y - self.y * other.x

    def get_length(self) -> float:
        """
        Get the length of this vector.

        :returns: Euclidean length
        :rtype: float
        """
        return math.hypot(self.x, self.y)

    def get_length_squared(self) -> float:
        """
        Get the squared length of this vector.

        Cheaper than get_length() when only comparing lengths.

        :returns: Squared Euclidean length
        :rtype: float
        """
        return self.x * self.x + self.y * self.y

    def distance_to(self, other: Vec2) -> float:
        """
        Get the distance to another point.

        :param other: The other point
        :type other: Vec2
        :returns: Euclidean distance
        :rtype: float
        """
        return (other - self).get_length()

    def normalize(self) -> Vec2:
        """
        Get a vector with the same direction and a length of 1.

        :returns: The unit vector
        :rtype: Vec2
        :raises ValueError: If this vector has zero length
        """
        length = self.get_length()
        if length == 0.0:
            raise ValueError("Cannot normalize a zero-length vector")
        return Vec2(self.x / length, self.y / length)

    def to_tuple(self) -> tuple[float, float]:
        """
        Convert to a tuple, for APIs that take (x, y) pairs.

        :returns: (x, y)
        :rtype: tuple[float, float]
        """
        return self.x, self.y

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)

    def __neg__(self) -> Vec2:
        return Vec2(-self.x, -self.y)

    def __mul__(self, factor: float) -> Vec2:
        return Vec2(self.x * factor, self.y * factor)

    def __rmul__(self, factor: float) -> Vec2:
        return self.__mul__(factor)

    def __truediv__(self, divisor: float) -> Vec2:
        return Vec2(self.x / divisor, self.y / divisor)
