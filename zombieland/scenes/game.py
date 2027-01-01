"""Game scene. For now it only shows the map."""
from __future__ import annotations

import numpy as np
import pygame

from zombieland import config
from zombieland.camera import Camera
from zombieland.renderer import MapRenderer
from zombieland.scenes.base import Scene


class GameScene(Scene):
    def __init__(self, tiles: np.ndarray) -> None:
        rows, cols = tiles.shape
        self.camera = Camera(cols * config.TILE_SIZE, rows * config.TILE_SIZE)
        self.renderer: MapRenderer | None = MapRenderer(tiles)

    def exit(self) -> None:
        self.renderer = None  # releases the chunk cache

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.pop()
        elif event.type == pygame.MOUSEWHEEL:
            self.camera.zoom_at(event.y, *pygame.mouse.get_pos())
        elif event.type == pygame.MOUSEMOTION and event.buttons[1]:
            self.camera.pan(-event.rel[0], -event.rel[1])

    def update(self, dt: float) -> None:
        keys = pygame.key.get_pressed()
        wsad = not pygame.key.get_mods() & pygame.KMOD_CTRL
        dx = (keys[pygame.K_RIGHT] or wsad and keys[pygame.K_d]) - (
            keys[pygame.K_LEFT] or wsad and keys[pygame.K_a]
        )
        dy = (keys[pygame.K_DOWN] or wsad and keys[pygame.K_s]) - (
            keys[pygame.K_UP] or wsad and keys[pygame.K_w]
        )
        if dx or dy:
            distance = config.CAMERA_PAN_SPEED * dt / (dx * dx + dy * dy) ** 0.5
            self.camera.pan(dx * distance, dy * distance)

    def draw(self, screen: pygame.Surface) -> None:
        self.camera.viewport = screen.get_size()
        self.renderer.draw(screen, self.camera)
