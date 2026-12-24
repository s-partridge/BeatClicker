"""
Camera placement and lens for viewing the 2D world.

Classes:
    CameraComponent: TransformComponent that converts between world and screen
"""

from beatclicker.engine.components.transform_component import TransformComponent
from beatclicker.engine.math.affine2d import Affine2D
from beatclicker.engine.math.vec2 import Vec2


class CameraComponent(TransformComponent):
    """
    TransformComponent that converts between world points and screen pixels.

    The inherited transform is the camera's placement in the world: its
    position is the world point at the center of the view, and rotating the
    camera counterclockwise turns the world clockwise on screen. The lens adds
    a zoom level and the size of the viewport it draws into.

    Matrices
    ========

    view converts world points into the camera's local space. It is the
    inverse of the camera's placement.

    world_to_screen converts world points to screen pixels. It applies the
    view, scales by the zoom, negates y (the world is y-up and screens count
    pixels downward), and moves the result to the center of the viewport.
    screen_to_world is its inverse.

    All matrices are rebuilt only when they are read after a value changes.

    Instance Variables
    ==================

    :ivar _zoom: Screen pixels per world unit
    :vartype _zoom: float
    :ivar _viewport_size: Size of the viewport in pixels
    :vartype _viewport_size: Vec2
    :ivar _view: Cached transform from world to camera space
    :vartype _view: Affine2D
    :ivar _world_to_screen: Cached transform from world to screen pixels
    :vartype _world_to_screen: Affine2D
    :ivar _screen_to_world: Cached transform from screen pixels to world
    :vartype _screen_to_world: Affine2D
    """

    def __init__(self, position: Vec2 = Vec2(), rotation: float = 0.0,
                 zoom: float = 1.0, viewport_size: Vec2 = Vec2(1.0, 1.0)) -> None:
        """
        Initialize the camera.

        :param position: World point at the center of the view. Defaults to
                         the origin.
        :type position: Vec2
        :param rotation: Camera rotation in radians. Defaults to 0.
        :type rotation: float
        :param zoom: Screen pixels per world unit. Defaults to 1.
        :type zoom: float
        :param viewport_size: Viewport size in pixels. Defaults to (1, 1).
        :type viewport_size: Vec2
        :raises ValueError: If zoom or either viewport dimension is not positive
        """
        super().__init__(position=position, rotation=rotation)
        _validate_zoom(zoom)
        _validate_viewport_size(viewport_size)
        self._zoom: float = zoom
        self._viewport_size: Vec2 = viewport_size
        self._view: Affine2D = Affine2D.identity()
        self._world_to_screen: Affine2D = Affine2D.identity()
        self._screen_to_world: Affine2D = Affine2D.identity()

    @property
    def zoom(self) -> float:
        """
        Get or set the zoom level in screen pixels per world unit.

        :returns: The zoom level
        :rtype: float
        :raises ValueError: On set, if the zoom is not positive
        """
        return self._zoom

    @zoom.setter
    def zoom(self, zoom: float) -> None:
        _validate_zoom(zoom)
        self._zoom = zoom
        self._transform_dirty = True

    @property
    def viewport_size(self) -> Vec2:
        """
        Get or set the size of the viewport in pixels.

        :returns: The viewport size
        :rtype: Vec2
        :raises ValueError: On set, if either dimension is not positive
        """
        return self._viewport_size

    @viewport_size.setter
    def viewport_size(self, viewport_size: Vec2) -> None:
        _validate_viewport_size(viewport_size)
        self._viewport_size = viewport_size
        self._transform_dirty = True

    def fit_to_bounds(self, minimum: Vec2, maximum: Vec2, margin: float = 0.0) -> None:
        """
        Center the camera on a world rectangle and zoom so all of it is visible.

        The rectangle is aligned with the world axes, so it fits exactly only
        when the camera's rotation is 0. The camera's scale is accounted for.

        :param minimum: Corner of the rectangle with the smallest x and y
        :type minimum: Vec2
        :param maximum: Corner of the rectangle with the largest x and y
        :type maximum: Vec2
        :param margin: World units to leave visible around each side.
                       Defaults to 0.
        :type margin: float
        :raises ValueError: If the rectangle, including margins, has no width
                            or no height
        """
        width = maximum.x - minimum.x + 2.0 * margin
        height = maximum.y - minimum.y + 2.0 * margin
        if width <= 0.0 or height <= 0.0:
            raise ValueError(f"Cannot fit a rectangle of size {width} x {height}")

        self.position = (minimum + maximum) / 2.0
        # A camera scaled up shows more of the world at the same zoom, so the
        # zoom needed to fit grows with the scale. Use the tighter axis so the
        # whole rectangle fits.
        self.zoom = min(self._viewport_size.x * self._scale.x / width,
                        self._viewport_size.y * self._scale.y / height)

    @property
    def view(self) -> Affine2D:
        """
        Get the transform from world space to the camera's local space.

        :returns: The inverse of the camera's placement
        :rtype: Affine2D
        """
        self._refresh_if_dirty()
        return self._view

    @property
    def world_to_screen(self) -> Affine2D:
        """
        Get the transform from world points to screen pixels.

        :returns: The world-to-screen transform
        :rtype: Affine2D
        """
        self._refresh_if_dirty()
        return self._world_to_screen

    @property
    def screen_to_world(self) -> Affine2D:
        """
        Get the transform from screen pixels to world points.

        :returns: The screen-to-world transform
        :rtype: Affine2D
        """
        self._refresh_if_dirty()
        return self._screen_to_world

    def _rebuild_transform(self) -> None:
        """
        Recompute the placement, view, and screen transforms.
        """
        super()._rebuild_transform()
        self._view = self._local_to_world.inverse()

        # Applied right to left: view, then zoom with y negated, then move the
        # camera's center to the center of the viewport
        viewport_center = self._viewport_size / 2.0
        self._world_to_screen = (Affine2D.from_translation(viewport_center)
                                 @ Affine2D.from_scale(Vec2(self._zoom, -self._zoom))
                                 @ self._view)
        self._screen_to_world = self._world_to_screen.inverse()


def _validate_zoom(zoom: float) -> None:
    """
    Check that a zoom level is positive.

    :param zoom: The zoom level
    :type zoom: float
    :raises ValueError: If the zoom is not positive
    """
    if zoom <= 0.0:
        raise ValueError(f"Zoom must be positive, got {zoom}")


def _validate_viewport_size(viewport_size: Vec2) -> None:
    """
    Check that both viewport dimensions are positive.

    :param viewport_size: The viewport size
    :type viewport_size: Vec2
    :raises ValueError: If either dimension is not positive
    """
    if viewport_size.x <= 0.0 or viewport_size.y <= 0.0:
        raise ValueError(f"Viewport dimensions must be positive, got {viewport_size}")
