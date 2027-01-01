"""Main menu and map selection."""
from __future__ import annotations

from pathlib import Path

import pygame

from zombieland import config
from zombieland.scenes.base import Scene
from zombieland.scenes.game import GameScene
from zombieland.spawner import SpawnError
from zombieland.tilemap import MapError, load_map
from zombieland.ui import ButtonList, draw_text


class _ButtonScene(Scene):
    """A screen with a title, an error message and a list of buttons."""

    title = ""

    def __init__(self) -> None:
        """Start with no buttons; subclasses add them in enter()."""
        self.buttons = ButtonList([])
        self.message = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Go back on Esc; pass everything else to the buttons."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.pop()
        else:
            self.buttons.handle_event(event)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the title, the message and the buttons."""
        screen.fill(config.COLOR_MENU_BACKGROUND)
        middle = screen.get_width() // 2
        draw_text(screen, self.title, (middle, config.MENU_TITLE_Y), config.TITLE_FONT_SIZE)
        draw_text(screen, self.message, (middle, config.MENU_MESSAGE_Y), color=config.COLOR_ERROR)
        self.buttons.draw(screen)


class MenuScene(_ButtonScene):
    """The main menu."""

    title = config.WINDOW_TITLE

    def enter(self) -> None:
        """Create the menu buttons."""
        self.buttons.items = [
            ("Play", lambda: self.manager.push(MapSelectScene())),
            ("Quit", self.manager.pop),
        ]


class MapSelectScene(_ButtonScene):
    """The list of maps to play."""

    title = "Choose a map"

    def enter(self) -> None:
        """List the map files found in MAPS_DIR."""
        paths = sorted(config.MAPS_DIR.glob("*.txt"))
        if not paths:
            self.message = f"No maps found in {config.MAPS_DIR}"
        self.buttons.items = [(path.stem, lambda path=path: self._play(path)) for path in paths]
        self.buttons.items.append(("Back", self.manager.pop))

    def _play(self, path: Path) -> None:
        """Start a game on the map, or show why it can't be played."""
        try:
            scene = GameScene(load_map(path))
        except (MapError, SpawnError, OSError) as error:
            self.message = f"Cannot load {path.name}: {error}"
            return
        self.message = ""
        self.manager.push(scene)
