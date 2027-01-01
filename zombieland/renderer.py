"""Map drawing."""
from __future__ import annotations

from collections import OrderedDict

import numpy as np
import pygame

from zombieland import config
from zombieland.camera import Camera
from zombieland.tilemap import TILE_TYPES

_PALETTE = [TILE_TYPES[i].color if i in TILE_TYPES else (0, 0, 0) for i in range(256)]


def _tiles_surface(tiles: np.ndarray) -> pygame.Surface:
    """One pixel per tile; TYPE_ID is the palette index."""
    surface = pygame.surfarray.make_surface(tiles.T)
    surface.set_palette(_PALETTE)
    return surface


class MapRenderer:
    def __init__(self, tiles: np.ndarray) -> None:
        self.tiles = tiles
        # (chunk row, chunk col, tile size in screen px) -> surface, least recently used first
        self._chunks: OrderedDict[tuple[int, int, int], pygame.Surface] = OrderedDict()
        self._cached_pixels = 0

    def draw(self, screen: pygame.Surface, camera: Camera) -> None:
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
