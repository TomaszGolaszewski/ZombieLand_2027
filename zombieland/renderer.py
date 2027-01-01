"""Map and unit drawing."""
from __future__ import annotations

from collections import OrderedDict
from functools import lru_cache

import numpy as np
import pygame

from zombieland import config
from zombieland.camera import Camera
from zombieland.combat import Bullets
from zombieland.tilemap import TILE_TYPES
from zombieland.units import CIVIL, SOLDER, ZOMBIE, Units

_PALETTE = [TILE_TYPES[i].color if i in TILE_TYPES else (0, 0, 0) for i in range(256)]
_UNIT_COLORS = [config.COLOR_SOLDER, config.COLOR_CIVIL, config.COLOR_ZOMBIE]
assert (SOLDER, CIVIL, ZOMBIE) == (0, 1, 2)  # the order of _UNIT_COLORS


def _tiles_surface(tiles: np.ndarray) -> pygame.Surface:
    """One pixel per tile; TYPE_ID is the palette index."""
    surface = pygame.surfarray.make_surface(tiles.T)
    surface.set_palette(_PALETTE)
    return surface


class MapRenderer:
    """Draws the map from cached, prerendered chunks."""

    def __init__(self, tiles: np.ndarray) -> None:
        """Keep a reference to the tiles; chunks are rendered when first seen."""
        self.tiles = tiles
        # (chunk row, chunk col, tile size in screen px) -> surface, least recently used first
        self._chunks: OrderedDict[tuple[int, int, int], pygame.Surface] = OrderedDict()
        self._cached_pixels = 0

    def draw(self, screen: pygame.Surface, camera: Camera) -> None:
        """Fill the screen with the visible map, simplified when a tile is at most one pixel."""
        screen.fill(config.COLOR_OUTSIDE)
        tile_px = config.TILE_SIZE * camera.zoom
        if tile_px <= 1:
            self._draw_overview(screen, camera.offset, round(1 / tile_px))
        else:
            self._draw_chunks(screen, camera.offset, round(tile_px))

    def _draw_overview(
        self, screen: pygame.Surface, offset: tuple[int, int], step: int
    ) -> None:
        """Zoomed far out: one screen pixel shows every step-th tile."""
        x, y = offset
        left, top = max(-x, 0), max(-y, 0)
        right, bottom = max(screen.get_width() - x, 0), max(screen.get_height() - y, 0)
        visible = self.tiles[top * step : bottom * step : step, left * step : right * step : step]
        if visible.size:
            screen.blit(_tiles_surface(visible), (x + left, y + top))

    def _draw_chunks(
        self, screen: pygame.Surface, offset: tuple[int, int], tile_px: int
    ) -> None:
        """Draw the chunks that overlap the screen."""
        x, y = offset
        rows, cols = self.tiles.shape
        chunk_px = config.CHUNK_TILES * tile_px
        # Exclusive ends, rounded up: -(-a // b) is ceil(a / b).
        first_row, first_col = max(-y // chunk_px, 0), max(-x // chunk_px, 0)
        end_row = -(-min(screen.get_height() - y, rows * tile_px) // chunk_px)
        end_col = -(-min(screen.get_width() - x, cols * tile_px) // chunk_px)
        screen.blits(
            [
                (self._chunk(row, col, tile_px), (x + col * chunk_px, y + row * chunk_px))
                for row in range(first_row, end_row)
                for col in range(first_col, end_col)
            ],
            doreturn=False,
        )

    def _chunk(self, row: int, col: int, tile_px: int) -> pygame.Surface:
        """Return a chunk from the cache, or render it and drop the least recently used ones."""
        key = (row, col, tile_px)
        if key in self._chunks:
            self._chunks.move_to_end(key)
            return self._chunks[key]

        size = config.CHUNK_TILES
        tiles = self.tiles[row * size : (row + 1) * size, col * size : (col + 1) * size]
        height, width = tiles.shape
        surface = pygame.transform.scale(
            _tiles_surface(tiles).convert(), (width * tile_px, height * tile_px)
        )
        self._chunks[key] = surface
        self._cached_pixels += surface.get_width() * surface.get_height()
        while self._cached_pixels > config.CHUNK_CACHE_PIXELS and len(self._chunks) > 1:
            _, old = self._chunks.popitem(last=False)
            self._cached_pixels -= old.get_width() * old.get_height()
        return surface


@lru_cache(maxsize=None)
def _square(size: int, color: tuple[int, int, int]) -> pygame.Surface:
    """A shared square surface, created once per size and colour."""
    surface = pygame.Surface((size, size)).convert()
    surface.fill(color)
    return surface


def draw_units(
    screen: pygame.Surface, camera: Camera, units: Units, selection: np.ndarray, alpha: float
) -> None:
    """Draw the visible units between their previous and current positions."""
    size = max(round(config.UNIT_SIZE * camera.zoom), config.UNIT_MIN_SCREEN_SIZE)
    margin = config.SELECTION_MARKER_MARGIN
    previous, current = units.previous[: units.count], units.position[: units.count]
    corners = (previous + (current - previous) * alpha) * camera.zoom + camera.offset - size / 2

    marker = _square(size + 2 * margin, config.COLOR_SELECTION)
    marked = np.round(corners[units.indices(selection)]).astype(int) - margin
    screen.blits([(marker, corner) for corner in marked.tolist()], doreturn=False)

    visible = ((corners > -size) & (corners < screen.get_size())).all(axis=1)
    surfaces = [_square(size, color) for color in _UNIT_COLORS]
    screen.blits(
        [
            (surfaces[unit_type], corner)
            for unit_type, corner in zip(
                units.type[: units.count][visible].tolist(),
                np.round(corners[visible]).astype(int).tolist(),
            )
        ],
        doreturn=False,
    )


def draw_bullets(screen: pygame.Surface, camera: Camera, bullets: Bullets, alpha: float) -> None:
    """Draw the bullets between their previous and current positions."""
    size = max(round(camera.zoom), config.BULLET_SCREEN_SIZE)
    positions = bullets.previous + (bullets.position - bullets.previous) * alpha
    corners = positions * camera.zoom + camera.offset - size / 2
    surface = _square(size, config.COLOR_BULLET)
    corners = np.round(corners).astype(int).tolist()
    screen.blits([(surface, corner) for corner in corners], doreturn=False)
