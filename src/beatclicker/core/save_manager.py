"""
Backward compatibility re-export for SaveManager.

The SaveManager class has been moved to engine/systems/file_system.py
and renamed to FileSystem. This module provides re-exports to maintain
backward compatibility during the migration.

.. deprecated::
    Import from beatclicker.engine.systems.file_system instead.
"""

from beatclicker.engine.systems.file_system import (
    FileSystem as SaveManager,
    SAVE_VERSION,
)

__all__ = [
    "SaveManager",
    "SAVE_VERSION",
]
