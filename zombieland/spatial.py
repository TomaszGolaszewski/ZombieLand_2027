"""Spatial grid: finding units that are close to each other."""
from __future__ import annotations

import numpy as np

# Cell key = row * _ROW + col, so the cells of one row have consecutive keys.
_ROW = 1 << 32


class SpatialGrid:
    """Points sorted by the square cell they are in. Coordinates must not be negative."""

    def __init__(self, positions: np.ndarray, cell_size: float) -> None:
        """Index the (x, y) positions; results refer to their row numbers."""
        self._cell_size = cell_size
        keys = self._keys(positions)
        self._order = np.argsort(keys, kind="stable")
        self._sorted_keys = keys[self._order]

    def near(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Pairs (point, indexed position) lying in the same or touching cells.

        Includes every pair at most cell_size apart on both axes, and some further ones.
        """
        keys = self._keys(points)
        rows = (keys + np.array([[-_ROW], [0], [_ROW]])).ravel()
        owners, found = _expand(
            np.searchsorted(self._sorted_keys, rows - 1, "left"),
            np.searchsorted(self._sorted_keys, rows + 1, "right"),
        )
        return owners % max(len(points), 1), self._order[found]

    def neighbour_pairs(self, limit: int) -> tuple[np.ndarray, np.ndarray]:
        """Each pair of indexed positions in the same or touching cells, once.

        A position is paired with at most `limit` later ones in its row and in the next row.
        """
        keys = self._sorted_keys
        first = np.concatenate(
            (np.arange(1, len(keys) + 1), np.searchsorted(keys, keys + _ROW - 1, "left"))
        )
        end = np.concatenate(
            (
                np.searchsorted(keys, keys + 1, "right"),
                np.searchsorted(keys, keys + _ROW + 1, "right"),
            )
        )
        owners, found = _expand(first, np.minimum(end, first + limit))
        return self._order[owners % max(len(keys), 1)], self._order[found]

    def _keys(self, positions: np.ndarray) -> np.ndarray:
        """Cell key of each position."""
        cells = (positions // self._cell_size).astype(np.int64)
        return cells[:, 1] * _ROW + cells[:, 0]


def _expand(starts: np.ndarray, ends: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """List every integer of every range [start, end), with the number of its range."""
    lengths = ends - starts
    owners = np.repeat(np.arange(len(starts)), lengths)
    shifts = starts - (np.cumsum(lengths) - lengths)
    return owners, np.arange(len(owners)) + shifts[owners]


def nearest(
    points: np.ndarray, positions: np.ndarray, radius: float
) -> tuple[np.ndarray, np.ndarray]:
    """Pairs (point, its nearest position), for the points with a position within the radius."""
    owners, found = SpatialGrid(positions, radius).near(points)
    offsets = positions[found] - points[owners]
    distance = np.hypot(offsets[:, 0], offsets[:, 1])
    close = distance <= radius
    owners, found, distance = owners[close], found[close], distance[close]
    order = np.lexsort((distance, owners))
    owners, first = np.unique(owners[order], return_index=True)
    return owners, found[order][first]


def touching(points: np.ndarray, positions: np.ndarray, size: float) -> np.ndarray:
    """For each point: is its square of the given size in contact with one at any position?"""
    owners, found = SpatialGrid(positions, size).near(points)
    contact = (np.abs(positions[found] - points[owners]) <= size).all(axis=1)
    result = np.zeros(len(points), dtype=bool)
    result[owners[contact]] = True
    return result


def separation(
    positions: np.ndarray, size: float, max_push: float, max_neighbours: int
) -> np.ndarray:
    """How far to push each square of the given size away from those it overlaps."""
    count = len(positions)
    first, second = SpatialGrid(positions, size).neighbour_pairs(max_neighbours)
    offsets = positions[second] - positions[first]
    overlap = size - np.abs(offsets).max(axis=1)
    touching_pairs = overlap > 0
    first, second = first[touching_pairs], second[touching_pairs]
    offsets, overlap = offsets[touching_pairs], overlap[touching_pairs]

    distance = np.hypot(offsets[:, 0], offsets[:, 1])
    same = np.flatnonzero(distance == 0)  # no direction to push in, so make one up
    offsets[same] = np.stack((np.cos(first[same]), np.sin(first[same])), axis=1)
    distance[same] = 1
    push = offsets * (overlap / 2 / distance)[:, None]
    total = np.stack(
        [
            np.bincount(second, push[:, axis], count) - np.bincount(first, push[:, axis], count)
            for axis in (0, 1)
        ],
        axis=1,
    )
    length = np.hypot(total[:, 0], total[:, 1])
    return total * (max_push / np.maximum(length, max_push))[:, None]
