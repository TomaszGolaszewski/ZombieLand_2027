"""Map files and tile properties. A map is a uint8 array indexed [row, col]."""
from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

import numpy as np

from zombieland import config


class TileType(NamedTuple):
    """Properties shared by all tiles with one TYPE_ID."""

    name: str
    color: tuple[int, int, int]
    walkable: bool
    blocks_bullets: bool


BASE = 1

TILE_TYPES = {
    0: TileType("Space", config.COLOR_SPACE, True, False),
    BASE: TileType("Base", config.COLOR_SPACE, True, False),
    3: TileType("Greenery", config.COLOR_GREENERY, True, False),
    5: TileType("Water", config.COLOR_WATER, False, False),
    7: TileType("Wall", config.COLOR_WALL, False, False),
    9: TileType("Building", config.COLOR_BUILDING, False, True),
}

_TOKENS = {str(type_id): type_id for type_id in TILE_TYPES}
_WALKABLE = np.zeros(256, dtype=bool)
_BLOCKS_BULLETS = np.ones(256, dtype=bool)
for _id, _tile in TILE_TYPES.items():
    _WALKABLE[_id] = _tile.walkable
    _BLOCKS_BULLETS[_id] = _tile.blocks_bullets


class MapError(ValueError):
    """The map file is not valid."""


def walkable_mask(tiles: np.ndarray) -> np.ndarray:
    """True where units may stand."""
    return _WALKABLE[tiles]


def blocks_bullets_mask(tiles: np.ndarray) -> np.ndarray:
    """True where bullets are stopped."""
    return _BLOCKS_BULLETS[tiles]


def load_map(path: str | Path) -> np.ndarray:
    """Read a map. Raises MapError for bad contents and OSError for an unreadable file."""
    try:
        lines = Path(path).read_text(encoding="utf-8").rstrip().splitlines()
    except UnicodeDecodeError as error:
        raise MapError("not a text file") from error
    if not lines:
        raise MapError("the map is empty")

    width = len(lines[0].split())
    tiles = np.empty((len(lines), width), dtype=np.uint8)
    for number, line in enumerate(lines, start=1):
        tokens = line.split()
        if not tokens:
            raise MapError(f"line {number}: empty row")
        if len(tokens) != width:
            raise MapError(f"line {number}: expected {width} values, got {len(tokens)}")
        try:
            tiles[number - 1] = [_TOKENS[token] for token in tokens]
        except KeyError as error:
            raise MapError(f"line {number}: unknown TYPE_ID {error}") from error
    return tiles


def save_map(path: str | Path, tiles: np.ndarray) -> None:
    """Write a map through a temporary file, so a crash can't destroy the old one."""
    temporary = Path(f"{path}.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as file:
        for row in tiles.tolist():
            file.write(" ".join(map(str, row)) + "\n")
    os.replace(temporary, path)


def tiles_at(positions: np.ndarray) -> np.ndarray:
    """[row, col] of the tile under each (x, y) position."""
    return (positions[..., ::-1] // config.TILE_SIZE).astype(np.int64)


def tile_centres(tiles: np.ndarray) -> np.ndarray:
    """(x, y) of the middle of each [row, col] tile."""
    return (tiles[..., ::-1] + 0.5) * config.TILE_SIZE


def squares_are_free(walkable: np.ndarray, positions: np.ndarray) -> np.ndarray:
    """For each (x, y): does a whole unit centred there stand on walkable tiles?

    Checks the tiles under the corners, which is enough while UNIT_SIZE <= TILE_SIZE.
    """
    rows, cols = walkable.shape
    half = config.UNIT_SIZE / 2
    low = np.floor((positions - half) / config.TILE_SIZE).astype(np.int64)
    high = np.ceil((positions + half) / config.TILE_SIZE).astype(np.int64) - 1
    left, top = low[..., 0], low[..., 1]
    right, bottom = high[..., 0], high[..., 1]
    inside = (left >= 0) & (top >= 0) & (right < cols) & (bottom < rows)
    left, right = np.clip(left, 0, cols - 1), np.clip(right, 0, cols - 1)
    top, bottom = np.clip(top, 0, rows - 1), np.clip(bottom, 0, rows - 1)
    return (
        inside
        & walkable[top, left]
        & walkable[top, right]
        & walkable[bottom, left]
        & walkable[bottom, right]
    )
