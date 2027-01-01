"""Choosing where units appear."""
from __future__ import annotations

import numpy as np

from zombieland import config
from zombieland.pathfinding import distance_field
from zombieland.tilemap import squares_are_free, tiles_at, walkable_mask
from zombieland.units import CIVIL, SOLDER, Units


class SpawnError(ValueError):
    """The map has no room for the starting units."""


def spawn_humans(tiles: np.ndarray, units: Units, rng: np.random.Generator) -> None:
    """Place the starting soldiers and civilians around the map centre."""
    walkable = walkable_mask(tiles)
    soldiers = _ring(walkable, config.SOLDER_SPAWN_RADIUS_MIN, config.SOLDER_SPAWN_RADIUS_MAX)
    civilians = _ring(walkable, config.CIVIL_SPAWN_RADIUS_MIN, config.CIVIL_SPAWN_RADIUS_MAX)

    # Zombies come from the map edge; where they can't get, the game could never end.
    edge = np.zeros_like(walkable)
    edge[[0, -1]] = edge[:, [0, -1]] = True
    spots = tiles_at(np.concatenate((soldiers, civilians)))
    reached = distance_field(walkable, np.argwhere(edge & walkable), stop_at=spots)
    reachable = reached[spots[:, 0] + 1, spots[:, 1] + 1] >= 0
    soldiers_reachable, civilians_reachable = np.split(reachable, [len(soldiers)])
    soldiers, civilians = soldiers[soldiers_reachable], civilians[civilians_reachable]

    for unit_type, name, allowed, count in (
        (SOLDER, "soldiers", soldiers, config.UNITS_NUMBER_SOLDER),
        (CIVIL, "civilians", civilians, config.UNITS_NUMBER_CIVIL),
    ):
        if len(allowed) < count:
            raise SpawnError(
                f"not enough free space near the map centre for {count} {name}"
                f" (room for {len(allowed)})"
            )
        units.add(unit_type, rng.choice(allowed, count, replace=False))


def _ring(walkable: np.ndarray, radius_min: float, radius_max: float) -> np.ndarray:
    """Free positions with radius_min <= distance from the map centre < radius_max.

    They lie on a grid with UNIT_SIZE spacing, so units on different ones don't overlap.
    """
    rows, cols = walkable.shape
    reach = int(radius_max // config.UNIT_SIZE)
    side = np.arange(-reach, reach + 1) * config.UNIT_SIZE
    offsets = np.stack(np.meshgrid(side, side), axis=-1).reshape(-1, 2)
    distance = np.hypot(offsets[:, 0], offsets[:, 1])
    offsets = offsets[(distance >= radius_min) & (distance < radius_max)]
    positions = offsets + np.array([cols, rows]) * config.TILE_SIZE / 2
    return positions[squares_are_free(walkable, positions)]
