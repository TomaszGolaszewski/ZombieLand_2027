"""Distance fields over the tile grid and steering along them."""
from __future__ import annotations

import numpy as np

from zombieland import config
from zombieland.tilemap import squares_are_free, tile_centres, tiles_at

UNREACHED = -1
BLOCKED = -2

# Sides first, then diagonals: (row, col) steps.
_STEPS = np.array([(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)])


def distance_field(
    walkable: np.ndarray, sources: np.ndarray, stop_at: np.ndarray | None = None
) -> np.ndarray:
    """Breadth-first distance, in tiles moved sideways, from the nearest [row, col] source.

    The result has a border of one BLOCKED tile, so tile [row, col] is at [row + 1, col + 1].
    With stop_at, the search ends as soon as all those tiles are reached.
    """
    rows, cols = walkable.shape
    stride = cols + 2
    padded = np.full((rows + 2, stride), BLOCKED, dtype=np.int32)
    padded[1:-1, 1:-1][walkable] = UNREACHED
    field = padded.ravel()  # a view

    frontier = np.unique((sources[:, 0] + 1) * stride + sources[:, 1] + 1)
    frontier = frontier[field[frontier] == UNREACHED]
    stop = None if stop_at is None else (stop_at[:, 0] + 1) * stride + stop_at[:, 1] + 1
    neighbours = np.array([[-stride], [stride], [-1], [1]])
    distance = 0
    while frontier.size:
        field[frontier] = distance
        if stop is not None and (field[stop] != UNREACHED).all():
            break
        found = (frontier + neighbours).ravel()
        found = found[field[found] == UNREACHED]
        # Drop duplicates: of equal tiles, only the one written last reads back its own number.
        order = np.arange(len(found), dtype=np.int32)
        field[found] = order
        frontier = found[field[found] == order]
        distance += 1
    return padded


def next_tiles(field: np.ndarray, tiles: np.ndarray) -> np.ndarray:
    """For each [row, col] tile, the neighbour closest to the source, without cutting corners."""
    around = tiles[:, None] + 1 + _STEPS
    distance = field[around[..., 0], around[..., 1]]
    up, down, left, right = (distance[:, :4] != BLOCKED).T
    usable = distance >= 0
    usable[:, 4] &= up & left
    usable[:, 5] &= up & right
    usable[:, 6] &= down & left
    usable[:, 7] &= down & right
    best = np.where(usable, distance, np.iinfo(np.int32).max).argmin(axis=1)
    return tiles + _STEPS[best]


def lines_are_free(walkable: np.ndarray, starts: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """For each pair of points: can a unit walk straight from start to end?"""
    length = np.abs(ends - starts).max(initial=0)
    samples = int(length / (config.UNIT_SIZE / 2)) + 2
    along = np.linspace(0, 1, samples)[:, None, None]
    return squares_are_free(walkable, starts + (ends - starts) * along).all(axis=0)


def next_waypoints(
    walkable: np.ndarray, field: np.ndarray, positions: np.ndarray, targets: np.ndarray
) -> np.ndarray:
    """The next point to walk straight to, for units heading to targets near the field source."""
    tiles = tiles_at(positions)
    following = tile_centres(next_tiles(field, tiles))
    clear = lines_are_free(walkable, positions, following)
    # A unit overlapping a neighbouring tile may be unable to turn until it is centred.
    waypoints = np.where(clear[:, None], following, tile_centres(tiles))

    offsets = targets - positions
    near = np.hypot(offsets[:, 0], offsets[:, 1]) <= config.ORDER_DIRECT_RANGE
    near |= field[tiles[:, 0] + 1, tiles[:, 1] + 1] == 0
    near = np.flatnonzero(near)
    direct = near[lines_are_free(walkable, positions[near], targets[near])]
    waypoints[direct] = targets[direct]
    return waypoints


def spread_targets(
    walkable: np.ndarray, x: float, y: float, count: int, occupied: np.ndarray
) -> np.ndarray:
    """Free positions around (x, y), nearest first, one per unit.

    All can be reached in a straight line from the centre of the tile at (x, y). In a very
    tight place there may be fewer positions than units, and then units share them.
    """
    spacing = config.ORDER_SPACING
    goal = np.array([x, y])
    centre = tile_centres(tiles_at(goal))
    steps = int(np.ceil(np.sqrt(count)))
    for reach in (steps, steps * 2, steps * 4):
        side = np.arange(-reach, reach + 1)
        grid = np.stack(np.meshgrid(side, side, indexing="ij"), axis=-1)
        free = np.ones(grid.shape[:2], dtype=bool)
        taken = np.round((occupied - goal) / spacing).astype(np.int64) + reach
        taken = taken[((taken >= 0) & (taken <= 2 * reach)).all(axis=1)]
        free[taken[:, 0], taken[:, 1]] = False
        points = goal + grid[free] * spacing
        points = points[lines_are_free(walkable, np.broadcast_to(centre, points.shape), points)]
        if len(points) >= count:
            break
    if not len(points):
        points = centre[None]
    distance = np.hypot(*(points - goal).T)
    return np.resize(points[np.argsort(distance, kind="stable")], (count, 2))
