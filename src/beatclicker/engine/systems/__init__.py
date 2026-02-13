"""
Engine systems - reusable infrastructure components.

Classes:
    EventDispatcher: Pub/sub event system for decoupled communication
"""

from beatclicker.engine.systems.event_dispatcher import EventDispatcher

__all__ = ["EventDispatcher"]
