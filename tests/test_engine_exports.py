"""Tests that every engine package exports the names it lists in __all__."""

import importlib

import pytest

ENGINE_PACKAGES = [
    "beatclicker.engine",
    "beatclicker.engine.components",
    "beatclicker.engine.controllers",
    "beatclicker.engine.hex",
    "beatclicker.engine.hexmap",
    "beatclicker.engine.math",
    "beatclicker.engine.systems",
    "beatclicker.engine.widgets",
]


@pytest.mark.parametrize("package_name", ENGINE_PACKAGES)
def test_all_names_exist(package_name: str) -> None:
    """
    __all__ lists names as strings, which refactoring tools do not rename.
    A stale entry breaks star imports, so every entry must resolve.
    """
    package = importlib.import_module(package_name)
    missing = [name for name in package.__all__ if not hasattr(package, name)]
    assert missing == []
