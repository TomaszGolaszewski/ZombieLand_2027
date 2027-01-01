"""Unit data: parallel numpy arrays, one entry per unit."""
from __future__ import annotations

import numpy as np

SOLDER = 0
CIVIL = 1
ZOMBIE = 2

_INITIAL_CAPACITY = 256


class Units:
    """Only the first `count` entries are in use.

    Removing units moves other units to new indices, so anything that outlives
    a simulation step must remember units by `id` and look them up with `indices`.
    """

    def __init__(self) -> None:
        """Start empty, with room for the first units already allocated."""
        self.count = 0
        self.position = np.empty((_INITIAL_CAPACITY, 2))  # x, y of the centre, world px
        self.previous = np.empty((_INITIAL_CAPACITY, 2))  # position one step ago
        self.type = np.empty(_INITIAL_CAPACITY, dtype=np.uint8)
        self.cooldown = np.empty(_INITIAL_CAPACITY)  # seconds until the next shot
        self.id = np.empty(_INITIAL_CAPACITY, dtype=np.int64)
        self._index_of_id = np.empty(_INITIAL_CAPACITY, dtype=np.int64)
        self._next_id = 0

    def add(self, unit_type: int, positions: np.ndarray) -> np.ndarray:
        """Add one unit per row of positions and return their ids."""
        start, end = self.count, self.count + len(positions)
        for name in ("position", "previous", "type", "cooldown", "id"):
            setattr(self, name, _grown(getattr(self, name), end))
        ids = np.arange(self._next_id, self._next_id + len(positions))
        self._next_id += len(positions)
        self._index_of_id = _grown(self._index_of_id, self._next_id)

        self.position[start:end] = positions
        self.previous[start:end] = positions
        self.type[start:end] = unit_type
        self.cooldown[start:end] = 0
        self.id[start:end] = ids
        self._index_of_id[ids] = np.arange(start, end)
        self.count = end
        return ids

    def remove(self, ids: np.ndarray) -> None:
        """Remove units, filling the gaps with units from the end."""
        removed = self.indices(ids)
        new_count = self.count - len(removed)
        gaps = removed[removed < new_count]
        movers = np.setdiff1d(np.arange(new_count, self.count), removed)
        for array in (self.position, self.previous, self.type, self.cooldown, self.id):
            array[gaps] = array[movers]
        self._index_of_id[self.id[gaps]] = gaps
        self._index_of_id[ids] = -1
        self.count = new_count

    def count_of(self, unit_type: int) -> int:
        """Number of units of one type."""
        return int(np.count_nonzero(self.type[: self.count] == unit_type))

    def indices(self, ids: np.ndarray) -> np.ndarray:
        """Current indices of units, in the order of ids; -1 for removed units."""
        return self._index_of_id[ids]


def _grown(array: np.ndarray, needed: int) -> np.ndarray:
    """Return the array, or a copy with its capacity doubled until `needed` entries fit."""
    capacity = len(array)
    if needed <= capacity:
        return array
    while capacity < needed:
        capacity *= 2
    bigger = np.empty((capacity, *array.shape[1:]), dtype=array.dtype)
    bigger[: len(array)] = array
    return bigger
