"""Main menu and map selection."""
from __future__ import annotations

from pathlib import Path

import pygame

from zombieland import config
from zombieland.scenes.base import Scene
from zombieland.scenes.game import GameScene
from zombieland.tilemap import MapError, load_map
from zombieland.ui import ButtonList, draw_text


class _ButtonScene(Scene):
    title = ""

    def __init__(self) -> None:
        self.buttons = ButtonList([])
        self.message = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.pop()
        else:
            self.buttons.handle_event(event)

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill(config.COLOR_MENU_BACKGROUND)
        middle = screen.get_width() // 2
        draw_text(screen, self.title, (middle, config.MENU_TITLE_Y), config.TITLE_FONT_SIZE)
        draw_text(screen, self.message, (middle, config.MENU_MESSAGE_Y), color=config.COLOR_ERROR)
        self.buttons.draw(screen)


class MenuScene(_ButtonScene):
    title = config.WINDOW_TITLE

    def enter(self) -> None:
        self.buttons.items = [
            ("Play", lambda: self.manager.push(MapSelectScene())),
            ("Quit", self.manager.pop),
        ]


class MapSelectScene(_ButtonScene):
    title = "Choose a map"

    def enter(self) -> None:
        paths = sorted(config.MAPS_DIR.glob("*.txt"))
        if not paths:
            self.message = f"No maps found in {config.MAPS_DIR}"
        self.buttons.items = [(path.stem, lambda path=path: self._play(path)) for path in paths]
        self.buttons.items.append(("Back", self.manager.pop))

    def _play(self, path: Path) -> None:
        try:
            tiles = load_map(path)
        except (MapError, OSError) as error:
            self.message = f"Cannot load {path.name}: {error}"
            return
        self.message = ""
        self.manager.push(GameScene(tiles))
