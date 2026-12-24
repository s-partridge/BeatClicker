"""
Position, rotation, and scale in 2D world space.

Classes:
    TransformComponent: Component holding a 2D transform from local to world space
"""

from beatclicker.engine.component import Component
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2


class TransformComponent(Component):
    """
    Component holding a position, rotation, and scale in 2D world space.

    Produces local_to_world, the Affine2D that scales, then rotates, then
    translates a point from the owner's local space into world space. Positions
    are in world units, not pixels.

    The matrix is rebuilt only after a value changes, and only when it is next
    read, so it is always current without depending on update() having run.
    Subclasses that derive additional matrices override _rebuild_transform().

    Instance Variables
    ==================

    :ivar _position: Position in world units
    :vartype _position: Vec2
    :ivar _rotation: Rotation in radians; positive rotates from +x toward +y
    :vartype _rotation: float
    :ivar _scale: Scale factor along each local axis
    :vartype _scale: Vec2
    :ivar _local_to_world: Cached transform from local to world space
    :vartype _local_to_world: Affine2D
    :ivar _transform_dirty: Whether the cached transform is out of date
    :vartype _transform_dirty: bool
    """

    def __init__(self, position: Vec2 = Vec2(), rotation: float = 0.0,
                 scale: Vec2 = Vec2(1.0, 1.0)) -> None:
        """
        Initialize the transform.

        :param position: Position in world units. Defaults to the origin.
        :type position: Vec2
        :param rotation: Rotation in radians. Defaults to 0.
        :type rotation: float
        :param scale: Scale factor along each local axis. Defaults to (1, 1).
        :type scale: Vec2
        """
        super().__init__()
        self._position: Vec2 = position
        self._rotation: float = rotation
        self._scale: Vec2 = scale
        self._local_to_world: Affine2D = Affine2D.identity()
        self._transform_dirty: bool = True

    @property
    def position(self) -> Vec2:
        """
        Get or set the position in world units.

        :returns: The position
        :rtype: Vec2
        """
        return self._position

    @position.setter
    def position(self, position: Vec2) -> None:
        self._position = position
        self._transform_dirty = True

    @property
    def rotation(self) -> float:
        """
        Get or set the rotation in radians.

        Positive angles rotate from +x toward +y, which is counterclockwise
        with y increasing upward.

        :returns: The rotation
        :rtype: float
        """
        return self._rotation

    @rotation.setter
    def rotation(self, rotation: float) -> None:
        self._rotation = rotation
        self._transform_dirty = True

    @property
    def scale(self) -> Vec2:
        """
        Get or set the scale factor along each local axis.

        :returns: The scale
        :rtype: Vec2
        """
        return self._scale

    @scale.setter
    def scale(self, scale: Vec2) -> None:
        self._scale = scale
        self._transform_dirty = True

    @property
    def local_to_world(self) -> Affine2D:
        """
        Get the transform from the owner's local space to world space.

        :returns: Scale, then rotation, then translation
        :rtype: Affine2D
        """
        self._refresh_if_dirty()
        return self._local_to_world

    def _refresh_if_dirty(self) -> None:
        """
        Rebuild cached matrices if a value has changed since the last rebuild.

        Subclasses call this before returning any cached matrix of their own.
        """
        if self._transform_dirty:
            self._rebuild_transform()
            self._transform_dirty = False

    def _rebuild_transform(self) -> None:
        """
        Recompute cached matrices from position, rotation, and scale.

        Called when a matrix is read after a value has changed. Subclasses that
        derive additional matrices from the transform should override this and
        call super()._rebuild_transform() first.
        """
        self._local_to_world = Affine2D.compose(self._position, self._rotation, self._scale)
