"""Game scene: input and drawing for the simulation."""
from __future__ import annotations

from functools import partial

import numpy as np
import pygame

from zombieland import config
from zombieland.camera import Camera
from zombieland.records import map_key
from zombieland.renderer import MapRenderer, draw_bullets, draw_units
from zombieland.scenes.base import Scene
from zombieland.scenes.game_over import GameOverScene
from zombieland.simulation import Simulation
from zombieland.spawner import spawn_rate
from zombieland.ui import draw_hud_lines, draw_text, format_time
from zombieland.units import CIVIL, SOLDER, ZOMBIE


class GameScene(Scene):
    """One game on one map."""

    def __init__(self, map_name: str, tiles: np.ndarray) -> None:
        """Raises SpawnError if the starting units don't fit on the map."""
        self._map_name = map_name
        self._tiles = tiles
        self._paused = False
        rows, cols = tiles.shape
        self.camera = Camera(cols * config.TILE_SIZE, rows * config.TILE_SIZE)
        self.renderer: MapRenderer | None = MapRenderer(tiles)
        self.simulation: Simulation | None = Simulation(tiles, np.random.default_rng())
        self._drag_start: tuple[float, float] | None = None  # world px; set while LMB is held

    def exit(self) -> None:
        """Release the chunk cache and the simulation."""
        self.renderer = None  # releases the chunk cache
        self.simulation = None

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle leaving, pause, zoom, mouse panning, selection and move orders."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.pop()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            self._paused = not self._paused
        elif event.type == pygame.MOUSEWHEEL:
            self.camera.zoom_at(event.y, *pygame.mouse.get_pos())
        elif event.type == pygame.MOUSEMOTION and event.buttons[1]:
            self.camera.pan(-event.rel[0], -event.rel[1])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == pygame.BUTTON_LEFT:
            self._drag_start = self.camera.screen_to_world(*event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == pygame.BUTTON_LEFT:
            self._finish_selection(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == pygame.BUTTON_RIGHT:
            self.simulation.order_move(*self.camera.screen_to_world(*event.pos))

    def update(self, dt: float) -> None:
        """Apply the held keys, advance the simulation and notice the end of the game."""
        keys = pygame.key.get_pressed()
        arrows = (
            keys[pygame.K_RIGHT] - keys[pygame.K_LEFT],
            keys[pygame.K_DOWN] - keys[pygame.K_UP],
        )
        wsad = (0, 0)
        if not pygame.key.get_mods() & pygame.KMOD_CTRL:
            wsad = (keys[pygame.K_d] - keys[pygame.K_a], keys[pygame.K_s] - keys[pygame.K_w])

        self._pan(*arrows, dt)
        if len(self.simulation.selection):
            self.simulation.move_direction = wsad
        else:
            self._pan(*wsad, dt)
        if not self._paused:
            self.simulation.advance(dt)
        if self.simulation.over:
            self.manager.replace(
                GameOverScene(
                    self.simulation.time,
                    map_key(self._map_name, self._tiles),
                    restart=partial(GameScene, self._map_name, self._tiles),
                )
            )

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the map, units, bullets, the selection box and the HUD."""
        self.camera.viewport = screen.get_size()
        self.renderer.draw(screen, self.camera)
        simulation = self.simulation
        draw_units(
            screen, self.camera, simulation.units, simulation.selection, simulation.alpha
        )
        draw_bullets(screen, self.camera, simulation.bullets, simulation.alpha)
        box = self._selection_box(pygame.mouse.get_pos())
        if box:
            pygame.draw.rect(screen, config.COLOR_SELECTION, box, 1)
        units = simulation.units
        draw_hud_lines(
            screen,
            [
                (f"Zombies: {units.count_of(ZOMBIE)}", config.COLOR_ZOMBIE),
                (f"Soldiers: {units.count_of(SOLDER)}", config.COLOR_SOLDER),
                (f"Civilians: {units.count_of(CIVIL)}", config.COLOR_CIVIL),
                (f"Spawn rate: {spawn_rate(simulation.time):.2f} zombies/s", config.COLOR_TEXT),
            ],
        )
        middle = screen.get_width() // 2
        background = config.COLOR_HUD_BACKGROUND
        time = format_time(simulation.time)
        draw_text(screen, time, (middle, config.HUD_Y), background=background)
        if self._paused:
            draw_text(screen, "Paused", (middle, config.HUD_PAUSE_Y), background=background)

    def _pan(self, dx: int, dy: int, dt: float) -> None:
        """Pan the camera in a direction at a constant screen speed."""
        if dx or dy:
            distance = config.CAMERA_PAN_SPEED * dt / (dx * dx + dy * dy) ** 0.5
            self.camera.pan(dx * distance, dy * distance)

    def _selection_box(self, mouse: tuple[int, int]) -> pygame.Rect | None:
        """The dragged box on the screen, or None if LMB isn't held or has barely moved."""
        if self._drag_start is None:
            return None
        x, y = self.camera.world_to_screen(*self._drag_start)
        box = pygame.Rect(x, y, mouse[0] - x, mouse[1] - y)
        box.normalize()
        return box if max(box.size) >= config.DRAG_THRESHOLD else None

    def _finish_selection(self, mouse: tuple[int, int]) -> None:
        """Select by box or click when LMB is released; Shift modifies the selection."""
        if self._drag_start is None:
            return
        x, y = self.camera.screen_to_world(*mouse)
        if self._selection_box(mouse):
            ids = self.simulation.soldiers_in_box(*self._drag_start, x, y)
        else:
            radius = config.SELECTION_CLICK_RADIUS / self.camera.zoom
            ids = self.simulation.soldier_at(x, y, radius)
        self._drag_start = None
        self.simulation.select(ids, modify=bool(pygame.key.get_mods() & pygame.KMOD_SHIFT))
