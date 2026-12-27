"""
Finding asset files by name.

Assets such as maps and textures are named by their path inside an asset
folder, such as "textures/starfield.png". Where the folders are is known only
to AssetFolders, so names do not depend on the working directory or on the
location of the file that mentions them.

The engine has one folder, and a game adds its own. The game's is searched
first, so a game can replace an engine asset by using the same name.

Classes:
    AssetFolders: Ordered list of folders to search for assets
"""

from pathlib import Path, PurePosixPath

# Assets that come with the engine
ENGINE_ASSETS_PATH = Path(__file__).resolve().parent / "assets"


class AssetFolders:
    """
    Ordered list of folders to search for assets.

    Instance Variables
    ==================

    :ivar _folders: The folders, in the order they are searched
    :vartype _folders: list[Path]
    """

    def __init__(self) -> None:
        """
        Initialize with only the engine's own folder.
        """
        self._folders: list[Path] = [ENGINE_ASSETS_PATH]

    def add_folder(self, folder: Path) -> None:
        """
        Add a folder to search before every folder already added.

        Adding a folder again moves it to the front.

        :param folder: The folder
        :type folder: Path
        :raises NotADirectoryError: If the folder does not exist
        """
        folder = folder.resolve()
        if not folder.is_dir():
            raise NotADirectoryError(f"Asset folder {folder} does not exist")
        if folder in self._folders:
            self._folders.remove(folder)
        self._folders.insert(0, folder)

    def find(self, name: str) -> Path:
        """
        Find an asset.

        :param name: The asset's path inside an asset folder, with forward
                     slashes, such as "textures/starfield.png"
        :type name: str
        :returns: The path of the first match
        :rtype: Path
        :raises ValueError: If the name is empty, is an absolute path, or uses
                            backslashes or ".."
        :raises FileNotFoundError: If no folder has the asset
        """
        # Names that work only on one system, or that reach outside the asset
        # folders, are rejected even where they would happen to work. A colon
        # covers Windows drive letters.
        path = PurePosixPath(name)
        if not path.parts or path.is_absolute() or ".." in path.parts or set(name) & {"\\", ":"}:
            raise ValueError(f"Asset name {name!r} must be a path inside an asset folder, "
                             "with forward slashes and no \"..\"")

        for folder in self._folders:
            candidate = folder / path
            if candidate.is_file():
                return candidate
        searched = ", ".join(str(folder) for folder in self._folders)
        raise FileNotFoundError(f"Asset {name!r} was not found in: {searched}")
