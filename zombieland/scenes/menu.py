"""Main menu and map selection."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from zombieland import config
from zombieland.scenes.base import ButtonScene, Scene
from zombieland.scenes.game import GameScene
from zombieland.scenes.records import RecordsScene
from zombieland.spawner import SpawnError
from zombieland.tilemap import MapError, load_map


class MenuScene(ButtonScene):
    """The main menu."""

    title = config.WINDOW_TITLE

    def enter(self) -> None:
        """Create the menu buttons."""
        self.buttons.items = [
            ("Play", lambda: self.manager.push(MapSelectScene("Choose a map", GameScene))),
            ("Records", lambda: self.manager.push(MapSelectScene("Records", RecordsScene))),
            ("Quit", self.manager.pop),
        ]


class MapSelectScene(ButtonScene):
    """The list of maps; choosing one opens a scene made from its file name and tiles."""

    def __init__(self, title: str, make_scene: Callable[..., Scene]) -> None:
        """make_scene is called as make_scene(map_name, tiles)."""
        super().__init__()
        self.title = title
        self._make_scene = make_scene

    def enter(self) -> None:
        """List the map files found in MAPS_DIR."""
        paths = sorted(config.MAPS_DIR.glob("*.txt"))
        if not paths:
            self.message = f"No maps found in {config.MAPS_DIR}"
        self.buttons.items = [(path.stem, lambda path=path: self._open(path)) for path in paths]
        self.buttons.items.append(("Back", self.manager.pop))

    def _open(self, path: Path) -> None:
        """Open the scene for the map, or show why it can't be opened."""
        try:
            scene = self._make_scene(path.name, load_map(path))
        except (MapError, SpawnError, OSError) as error:
            self.message = f"Cannot load {path.name}: {error}"
            return
        self.message = ""
        self.manager.push(scene)
