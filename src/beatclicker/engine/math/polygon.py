"""
Measurements of polygons.

Functions:
    get_distance_to_polygon: Distance from a point to a filled polygon
"""

from typing import Sequence

from beatclicker.engine.math.vec2 import Vec2


def get_distance_to_polygon(point: Vec2, corners: Sequence[Vec2]) -> float:
    """
    Get the distance from a point to a filled polygon.

    :param point: The point
    :type point: Vec2
    :param corners: The polygon's corners, in either direction. It may have
                    dents, but its sides must not cross.
    :type corners: Sequence[Vec2]
    :returns: The distance to the nearest side, or 0 if the point is inside
    :rtype: float
    """
    is_inside = False
    nearest = float("inf")
    for index, end in enumerate(corners):
        start = corners[index - 1]

        # A ray going right from a point inside the polygon crosses its sides
        # an odd number of times
        if (start.y > point.y) != (end.y > point.y):
            crossing_x = start.x + (point.y - start.y) * (end.x - start.x) / (end.y - start.y)
            if crossing_x > point.x:
                is_inside = not is_inside

        # The nearest point on the side, as a fraction of the way along it
        side = end - start
        length_squared = side.get_length_squared()
        fraction = 0.0
        if length_squared > 0.0:
            fraction = min(1.0, max(0.0, (point - start).dot(side) / length_squared))
        nearest = min(nearest, point.distance_to(start + side * fraction))

    return 0.0 if is_inside else nearest
