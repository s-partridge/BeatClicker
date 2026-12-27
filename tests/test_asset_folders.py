"""Tests for finding asset files by name."""

import os
from pathlib import Path

import pytest

from beatclicker.engine.asset_folders import AssetFolders


def write_asset(folder: Path, name: str) -> Path:
    """Create an empty asset file, and the folders above it."""
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


def test_finds_an_asset_by_name(tmp_path: Path) -> None:
    expected = write_asset(tmp_path, "textures/stars.png")
    assets = AssetFolders()
    assets.add_folder(tmp_path)
    assert assets.find("textures/stars.png") == expected


def test_does_not_depend_on_the_working_directory(tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """A folder added by a relative path is still found after moving elsewhere."""
    expected = write_asset(tmp_path / "game", "map.hexmap")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    assets = AssetFolders()

    monkeypatch.chdir(tmp_path)
    assets.add_folder(Path("game"))
    monkeypatch.chdir(elsewhere)

    assert os.path.samefile(assets.find("map.hexmap"), expected)


def test_later_folders_are_searched_first(tmp_path: Path) -> None:
    write_asset(tmp_path / "first", "shared.png")
    write_asset(tmp_path / "first", "only_first.png")
    write_asset(tmp_path / "second", "shared.png")
    assets = AssetFolders()
    assets.add_folder(tmp_path / "first")
    assets.add_folder(tmp_path / "second")

    assert assets.find("shared.png").parent.name == "second"
    assert assets.find("only_first.png").parent.name == "first"


def test_adding_a_folder_again_moves_it_to_the_front(tmp_path: Path) -> None:
    write_asset(tmp_path / "first", "shared.png")
    write_asset(tmp_path / "second", "shared.png")
    assets = AssetFolders()
    for name in ["first", "second", "first"]:
        assets.add_folder(tmp_path / name)
    assert assets.find("shared.png").parent.name == "first"


def test_missing_asset_says_where_it_looked(tmp_path: Path) -> None:
    assets = AssetFolders()
    assets.add_folder(tmp_path)
    with pytest.raises(FileNotFoundError) as error:
        assets.find("textures/missing.png")
    assert "textures/missing.png" in str(error.value)
    assert str(tmp_path.resolve()) in str(error.value)


def test_a_folder_is_not_an_asset(tmp_path: Path) -> None:
    write_asset(tmp_path, "textures/stars.png")
    assets = AssetFolders()
    assets.add_folder(tmp_path)
    with pytest.raises(FileNotFoundError):
        assets.find("textures")


@pytest.mark.parametrize("name", [
    "", ".", "/etc/passwd", "../outside.png", "textures/../../outside.png",
    "textures\\stars.png", "C:/stars.png",
])
def test_rejects_names_that_are_not_inside_a_folder(name: str) -> None:
    with pytest.raises(ValueError):
        AssetFolders().find(name)


def test_rejects_a_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(NotADirectoryError):
        AssetFolders().add_folder(tmp_path / "missing")
