"""Shooting: choosing targets and flying bullets."""
from __future__ import annotations

import numpy as np

from zombieland import config
from zombieland.spatial import SpatialGrid


def first_obstacle(blocks: np.ndarray, starts: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """Where each segment first enters a blocking tile or leaves the map.

    Given as a fraction of the segment, 0 to 1, or inf if nothing is in the way. Exact: the
    segments are cut at every tile border they cross, and each piece lies in one tile.
    """
    size = config.TILE_SIZE
    delta = ends - starts
    crossings = int(np.abs(delta).max(initial=0) // size) + 1
    forward = delta > 0
    first_border = np.where(forward, starts // size + 1, np.ceil(starts / size) - 1)
    borders = first_border[..., None] + np.where(forward, 1, -1)[..., None] * np.arange(crossings)
    moving = np.where(delta == 0, 1, delta)[..., None]
    cuts = np.where(delta[..., None] == 0, 1, (borders * size - starts[..., None]) / moving)
    count = len(starts)
    cuts = np.concatenate(
        (np.zeros((count, 1)), cuts.reshape(count, 2 * crossings), np.ones((count, 1))), axis=1
    )
    cuts = np.sort(np.minimum(cuts, 1), axis=1)

    middles = (cuts[:, :-1] + cuts[:, 1:]) / 2
    points = starts[:, None] + delta[:, None] * middles[..., None]
    cols, rows = np.moveaxis(np.floor(points / size).astype(np.int64), -1, 0)
    height, width = blocks.shape
    outside = (rows < 0) | (cols < 0) | (rows >= height) | (cols >= width)
    blocked = outside | blocks[np.clip(rows, 0, height - 1), np.clip(cols, 0, width - 1)]
    blocked &= np.diff(cuts, axis=1) > 1e-9  # skip the empty pieces between equal cuts
    return np.where(blocked, cuts[:, :-1], np.inf).min(axis=1)


def choose_targets(
    blocks: np.ndarray, shooters: np.ndarray, zombies: np.ndarray, max_range: float
) -> tuple[np.ndarray, np.ndarray]:
    """Pairs (shooter, its nearest visible zombie), for the shooters that have one in range."""
    owners, found = SpatialGrid(zombies, max_range).near(shooters)
    distance = np.hypot(*(zombies[found] - shooters[owners]).T)
    in_range = distance <= max_range
    owners, found, distance = owners[in_range], found[in_range], distance[in_range]
    order = np.lexsort((distance, owners))
    owners, found = owners[order], found[order]
    rank = np.arange(len(owners)) - np.searchsorted(owners, owners)  # 0 is the nearest

    # Usually one of the nearest is visible, so look further only for shooters without a target.
    # shortcut: a big crowd hidden behind a building is all checked in every step; remember
    # the failure for a few steps if that shows up in the benchmark.
    targets = np.full(len(shooters), -1)
    low, high = 0, 4
    while True:
        waiting = (rank >= low) & (targets[owners] < 0)
        if not waiting.any():
            break
        tested = np.flatnonzero(waiting & (rank < high))
        views = first_obstacle(blocks, shooters[owners[tested]], zombies[found[tested]])
        visible = tested[np.isinf(views)][::-1]  # the nearest is written last and stays
        targets[owners[visible]] = found[visible]
        low, high = high, high * 4
    with_target = np.flatnonzero(targets >= 0)
    return with_target, targets[with_target]


class Bullets:
    """All bullets in flight. They see only zombies, so they pass through humans."""

    def __init__(self) -> None:
        """Start with no bullets."""
        self.position = np.empty((0, 2))
        self.previous = np.empty((0, 2))  # position one step ago
        self._direction = np.empty((0, 2))
        self._range_left = np.empty(0)

    def fire(self, origins: np.ndarray, aims: np.ndarray) -> None:
        """Add a bullet at each origin, flying towards its aim up to the firing range."""
        offsets = aims - origins
        distance = np.maximum(np.hypot(offsets[:, 0], offsets[:, 1]), 1e-9)
        self.position = np.concatenate((self.position, origins))
        self.previous = np.concatenate((self.previous, origins))
        self._direction = np.concatenate((self._direction, offsets / distance[:, None]))
        self._range_left = np.concatenate(
            (self._range_left, np.full(len(origins), float(config.SOLDER_RANGE)))
        )

    def advance(self, blocks: np.ndarray, zombies: np.ndarray, dt: float) -> np.ndarray:
        """Move the bullets and return the row numbers of the zombie positions they hit."""
        reach = config.BULLET_SPEED * dt
        half = config.UNIT_SIZE / 2
        starts = self.position
        lengths = np.minimum(self._range_left, reach)
        ends = starts + self._direction * lengths[:, None]
        wall = first_obstacle(blocks, starts, ends)

        # A zombie touching the segment is at most this far from its middle on both axes.
        grid = SpatialGrid(zombies, reach / 2 + half)
        bullets, found = grid.near((starts + ends) / 2)
        entry = _square_entry(starts[bullets], ends[bullets], zombies[found], half)
        hits = np.flatnonzero(entry <= np.minimum(wall[bullets], 1))
        hits = hits[np.argsort(entry[hits], kind="stable")]
        used, killed = _resolve_hits(bullets[hits], found[hits], len(starts), len(zombies))

        flying = ~used & np.isinf(wall) & (self._range_left > reach)
        self.previous = starts[flying]
        self.position = ends[flying]
        self._direction = self._direction[flying]
        self._range_left = self._range_left[flying] - reach
        return np.flatnonzero(killed)


def _square_entry(
    starts: np.ndarray, ends: np.ndarray, centres: np.ndarray, half: float
) -> np.ndarray:
    """Fraction of each segment at which it enters its square; inf if it misses the square."""
    delta = ends - starts
    delta = np.where(delta == 0, 1e-12, delta)
    one, other = (centres - half - starts) / delta, (centres + half - starts) / delta
    enter = np.maximum(np.minimum(one, other).max(axis=1), 0)
    leave = np.maximum(one, other).min(axis=1)
    return np.where(enter <= leave, enter, np.inf)


def _resolve_hits(
    bullets: np.ndarray, zombies: np.ndarray, bullet_count: int, zombie_count: int
) -> tuple[np.ndarray, np.ndarray]:
    """Go through possible hits in time order; each bullet kills one zombie, each dies once."""
    used = np.zeros(bullet_count, dtype=np.bool_)
    killed = np.zeros(zombie_count, dtype=np.bool_)
    for i in range(len(bullets)):
        if not used[bullets[i]] and not killed[zombies[i]]:
            used[bullets[i]] = True
            killed[zombies[i]] = True
    return used, killed
