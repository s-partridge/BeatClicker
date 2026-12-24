"""
Entity that views the 2D world.

Classes:
    CameraEntity: SceneEntity whose root transform is a CameraComponent
"""

from beatclicker.engine.components.camera_component import CameraComponent
from beatclicker.engine.scene_entity import SceneEntity


class CameraEntity(SceneEntity):
    """
    SceneEntity whose root transform is a CameraComponent.

    The entity creates its camera and passes it to SceneEntity, which takes
    ownership of it as the root transform.

    Instance Variables
    ==================

    :ivar _camera_component: The root transform, typed as a camera
    :vartype _camera_component: CameraComponent
    """

    def __init__(
        self,
        name: str | None = None,
        active: bool = True,
        updatable: bool = True,
        camera: CameraComponent | None = None,
    ) -> None:
        """
        Initialize the camera entity.

        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        :param active: Whether this entity participates in update traversal.
                       Defaults to True.
        :type active: bool
        :param updatable: Whether this entity's components and _on_update()
                          are updated. Defaults to True.
        :type updatable: bool
        :param camera: Camera for this entity to take ownership of. If None, a
                       default CameraComponent is created. Defaults to None.
        :type camera: CameraComponent or None
        """
        if camera is None:
            camera = CameraComponent()
        super().__init__(name=name, active=active, updatable=updatable, transform=camera)
        self._camera_component: CameraComponent = camera

    @property
    def camera_component(self) -> CameraComponent:
        """
        Get the entity's camera.

        :returns: The camera, which is also the root transform
        :rtype: CameraComponent
        """
        return self._camera_component
