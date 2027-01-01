"""Distance fields over the tile grid and steering along them."""
from __future__ import annotations

import numpy as np

from zombieland import config
from zombieland.tilemap import squares_are_free, tile_centres, tiles_at

UNREACHED = -1
BLOCKED = -2

# Sides first, then diagonals: (row, col) steps.
_STEPS = np.array([(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)])


# What one BFS level costs on top of its tiles, in tiles; matters for narrow frontiers.
_LEVEL_COST = 200


def _empty_field(walkable: np.ndarray) -> np.ndarray:
    """A field with nothing reached yet, with a border of one BLOCKED tile."""
    rows, cols = walkable.shape
    field = np.full((rows + 2, cols + 2), BLOCKED, dtype=np.int32)
    field[1:-1, 1:-1][walkable] = UNREACHED
    return field


def _start(field: np.ndarray, sources: np.ndarray) -> np.ndarray:
    """Mark the [row, col] sources in an empty field and return them as the first frontier."""
    frontier = np.unique((sources[:, 0] + 1) * field.shape[1] + sources[:, 1] + 1)
    flat = field.ravel()  # a view
    frontier = frontier[flat[frontier] == UNREACHED]
    flat[frontier] = 0
    return frontier


def _grow(
    flat: np.ndarray, stride: int, frontier: np.ndarray, distance: int, work: int
) -> tuple[np.ndarray, int]:
    """Continue a breadth-first search for about `work` tiles, at least one level.

    The frontier holds the flat indices of all tiles at `distance`; returns the new pair.
    """
    neighbours = np.array([[-stride], [stride], [-1], [1]])
    while frontier.size and work > 0:
        work -= frontier.size + _LEVEL_COST
        found = (frontier + neighbours).ravel()
        found = found[flat[found] == UNREACHED]
        # Drop duplicates: of equal tiles, only the one written last reads back its own number.
        order = np.arange(len(found), dtype=np.int32)
        flat[found] = order
        frontier = found[flat[found] == order]
        distance += 1
        flat[frontier] = distance
    return frontier, distance


def distance_field(
    walkable: np.ndarray, sources: np.ndarray, stop_at: np.ndarray | None = None
) -> np.ndarray:
    """Breadth-first distance, in tiles moved sideways, from the nearest [row, col] source.

    The result has a border of one BLOCKED tile, so tile [row, col] is at [row + 1, col + 1].
    With stop_at, the search ends as soon as all those tiles are reached.
    """
    field = _empty_field(walkable)
    flat, stride = field.ravel(), field.shape[1]
    frontier, distance = _start(field, sources), 0
    stop = None if stop_at is None else (stop_at[:, 0] + 1) * stride + stop_at[:, 1] + 1
    while frontier.size:
        if stop is not None and (flat[stop] != UNREACHED).all():
            break
        frontier, distance = _grow(flat, stride, frontier, distance, work=1)
    return field


class FlowField:
    """The distance field all zombies share, kept up to date with the humans' tiles.

    A new field is built in the background, several steps long on a big map, and
    replaces `field` only when complete.
    """

    def __init__(self, walkable: np.ndarray, sources: np.ndarray) -> None:
        """Compute the first field at once; sources are the humans' [row, col] tiles."""
        self._empty = _empty_field(walkable)
        self._sources = np.unique(sources, axis=0)
        self.field = distance_field(walkable, sources)
        self._next = self._empty.copy()
        self._frontier: np.ndarray | None = None  # None when nothing is being built
        self._distance = 0
        self._steps_since_start = 0

    def update(self, sources: np.ndarray) -> bool:
        """Do one simulation step's share of work. True when `field` has been replaced."""
        self._steps_since_start += 1
        if self._frontier is None:
            if self._steps_since_start < config.FLOW_FIELD_INTERVAL * config.SIM_TICK_RATE:
                return False
            sources = np.unique(sources, axis=0)
            if np.array_equal(sources, self._sources):
                return False
            self._sources = sources
            self._steps_since_start = 0
            self._distance = 0
            np.copyto(self._next, self._empty)
            self._frontier = _start(self._next, sources)

        self._frontier, self._distance = _grow(
            self._next.ravel(),
            self._next.shape[1],
            self._frontier,
            self._distance,
            config.FLOW_FIELD_WORK_PER_STEP,
        )
        if self._frontier.size:
            return False
        self._frontier = None
        self.field, self._next = self._next, self.field
        return True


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
    at_source = field[tiles[:, 0] + 1, tiles[:, 1] + 1] == 0
    clear &= ~at_source
    # A unit overlapping a neighbouring tile may be unable to turn until it is centred,
    # and every target can be reached straight from the centre of the source tile.
    waypoints = np.where(clear[:, None], following, tile_centres(tiles))

    offsets = targets - positions
    near = np.hypot(offsets[:, 0], offsets[:, 1]) <= config.ORDER_DIRECT_RANGE
    near = np.flatnonzero(near | at_source)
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
