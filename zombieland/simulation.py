"""The game rules, advanced in fixed time steps. Knows nothing about drawing or input."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from zombieland import config
from zombieland.pathfinding import distance_field, next_waypoints, spread_targets
from zombieland.spawner import spawn_humans
from zombieland.tilemap import squares_are_free, tiles_at, walkable_mask
from zombieland.units import SOLDER, ZOMBIE, Units

STEP = 1 / config.SIM_TICK_RATE


@dataclass
class MoveOrder:
    """One RMB order; its soldiers share the distance field. Arrays have a row per soldier."""

    field: np.ndarray
    ids: np.ndarray
    targets: np.ndarray
    waypoints: np.ndarray

    def keep(self, mask: np.ndarray) -> None:
        """Drop the soldiers for which the mask is False."""
        self.ids = self.ids[mask]
        self.targets = self.targets[mask]
        self.waypoints = self.waypoints[mask]


class Simulation:
    """The state of one game: units, selection and orders."""

    def __init__(self, tiles: np.ndarray, rng: np.random.Generator) -> None:
        """Raises SpawnError if the starting units don't fit on the map."""
        self.walkable = walkable_mask(tiles)
        self.units = Units()
        spawn_humans(tiles, self.units, rng)
        self.selection = np.empty(0, dtype=np.int64)  # ids of the selected soldiers
        self.orders: list[MoveOrder] = []
        self.move_direction = (0, 0)  # direct control of the selected soldiers
        self._unspent = 0.0

    @property
    def alpha(self) -> float:
        """How far between the previous and the current step to draw, 0 to 1."""
        return self._unspent / STEP

    def advance(self, dt: float) -> None:
        """Run the steps due after dt seconds of real time."""
        self._unspent = min(self._unspent + dt, config.MAX_CATCH_UP_STEPS * STEP)
        while self._unspent >= STEP:
            self._unspent -= STEP
            self.step()

    def step(self) -> None:
        """Advance by one fixed step: direct control first, then move orders."""
        units = self.units
        units.previous[: units.count] = units.position[: units.count]
        self._move_directly()
        for order in self.orders:
            self._follow(order)
        self.orders = [order for order in self.orders if len(order.ids)]

    # Selection

    def soldiers_in_box(self, x1: float, y1: float, x2: float, y2: float) -> np.ndarray:
        """Ids of the soldiers touched by the box with these opposite corners."""
        half = config.UNIT_SIZE / 2
        low = np.array([min(x1, x2), min(y1, y2)]) - half
        high = np.array([max(x1, x2), max(y1, y2)]) + half
        soldiers = self._soldiers()
        position = self.units.position[soldiers]
        return self.units.id[soldiers[((position >= low) & (position <= high)).all(axis=1)]]

    def soldier_at(self, x: float, y: float, radius: float) -> np.ndarray:
        """Id of the soldier nearest to the point, or an empty array if none is in the radius."""
        soldiers = self._soldiers()
        distance = np.hypot(*(self.units.position[soldiers] - (x, y)).T)
        nearest = np.argsort(distance)[:1]
        return self.units.id[soldiers[nearest[distance[nearest] <= radius]]]

    def select(self, ids: np.ndarray, modify: bool = False) -> None:
        """Select these soldiers only. With modify, add them, or remove them if all are selected."""
        if not modify:
            self.selection = ids
        elif np.isin(ids, self.selection).all():
            self.selection = np.setdiff1d(self.selection, ids)
        else:
            self.selection = np.union1d(self.selection, ids)

    # Movement

    def order_move(self, x: float, y: float) -> None:
        """Send the selected soldiers to a place. Ignored if it isn't walkable."""
        goal = tiles_at(np.array([[x, y]]))
        row, col = goal[0]
        rows, cols = self.walkable.shape
        if not (0 <= row < rows and 0 <= col < cols and self.walkable[row, col]):
            return
        if not len(self.selection):
            return
        positions = self.units.position[self.units.indices(self.selection)]
        tiles = tiles_at(positions)
        field = distance_field(self.walkable, goal, stop_at=tiles)
        can_reach = field[tiles[:, 0] + 1, tiles[:, 1] + 1] >= 0
        ids, positions = self.selection[can_reach], positions[can_reach]
        if not len(ids):
            return
        self._cancel_orders(ids)
        targets = spread_targets(self.walkable, x, y, len(ids), self._taken_places(ids))
        waypoints = next_waypoints(self.walkable, field, positions, targets)
        self.orders.append(MoveOrder(field, ids, targets, waypoints))

    def _soldiers(self) -> np.ndarray:
        """Current indices of all soldiers."""
        return np.flatnonzero(self.units.type[: self.units.count] == SOLDER)

    def _taken_places(self, moving_ids: np.ndarray) -> np.ndarray:
        """Where humans other than the given ones stand or are going to stand."""
        units = self.units
        places = units.position[: units.count].copy()
        for order in self.orders:
            places[units.indices(order.ids)] = order.targets
        humans = units.type[: units.count] != ZOMBIE
        humans[units.indices(moving_ids)] = False
        return places[humans]

    def _cancel_orders(self, ids: np.ndarray) -> None:
        """Take these soldiers out of their orders; step() removes the empty orders."""
        for order in self.orders:
            order.keep(~np.isin(order.ids, ids))

    def _move_directly(self) -> None:
        """Move the selection in move_direction, which cancels its orders."""
        direction = np.array(self.move_direction, dtype=float)
        if not direction.any() or not len(self.selection):
            return
        self._cancel_orders(self.selection)
        direction *= config.SOLDER_SPEED * STEP / np.hypot(*direction)
        soldiers = self.units.indices(self.selection)
        self._move(soldiers, np.broadcast_to(direction, (len(soldiers), 2)))

    def _follow(self, order: MoveOrder) -> None:
        """Move an order's soldiers to their waypoints, then pick new ones or finish."""
        position = self.units.position
        soldiers = self.units.indices(order.ids)
        offsets = order.waypoints - position[soldiers]
        distance = np.hypot(offsets[:, 0], offsets[:, 1])
        reach = config.SOLDER_SPEED * STEP
        scale = reach / np.maximum(distance, reach)  # 1 when the waypoint is within reach
        self._move(soldiers, offsets * scale[:, None])

        arrived = np.flatnonzero(distance <= reach)
        if not len(arrived):
            return
        finished = (order.waypoints[arrived] == order.targets[arrived]).all(axis=1)
        turning = arrived[~finished]
        order.waypoints[turning] = next_waypoints(
            self.walkable, order.field, position[soldiers[turning]], order.targets[turning]
        )
        going = np.ones(len(order.ids), dtype=bool)
        going[arrived[finished]] = False
        order.keep(going)

    def _move(self, indices: np.ndarray, deltas: np.ndarray) -> None:
        """Move units, testing each axis separately so that they slide along obstacles."""
        position = self.units.position[indices]
        for axis in (0, 1):
            moved = position.copy()
            moved[:, axis] += deltas[:, axis]
            free = squares_are_free(self.walkable, moved)
            position[free] = moved[free]
        self.units.position[indices] = position
