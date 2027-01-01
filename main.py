"""ZombieLand entry point: arguments, window and main loop."""
from __future__ import annotations

import argparse
from pathlib import Path

import pygame

from zombieland import config
from zombieland.scenes.base import SceneManager
from zombieland.scenes.game import GameScene
from zombieland.scenes.menu import MenuScene
from zombieland.spawner import SpawnError
from zombieland.tilemap import MapError, load_map


def main() -> None:
    """Parse the arguments, open the window and run scenes until none is left."""
    parser = argparse.ArgumentParser(description="Top-down zombie survival game")
    parser.add_argument("--map", help="map file to play, skipping the menu")
    args = parser.parse_args()

    manager = SceneManager()
    manager.push(MenuScene())
    if args.map:
        try:
            manager.push(GameScene(Path(args.map).name, load_map(args.map)))
        except (MapError, SpawnError, OSError) as error:
            parser.error(f"cannot load {args.map}: {error}")

    pygame.init()
    pygame.display.set_caption(config.WINDOW_TITLE)
    pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.RESIZABLE)
    clock = pygame.time.Clock()
    manager.apply_changes()
    while manager.top:
        dt = clock.tick(config.MAX_FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return
            manager.top.handle_event(event)
        manager.top.update(dt)
        manager.top.draw(pygame.display.get_surface())
        pygame.display.flip()
        manager.apply_changes()
    pygame.quit()


if __name__ == "__main__":
    main()
