"""
Lifecycle state shared by engine objects.

Classes:
    ObjectState: Enum of lifecycle states
"""

from enum import Enum


class ObjectState(Enum):
    """
    Lifecycle state of an engine object.

    An object starts CREATED, becomes READY when set up, and becomes
    DESTROYED when torn down.
    """

    CREATED = "created"
    READY = "ready"
    DESTROYED = "destroyed"
