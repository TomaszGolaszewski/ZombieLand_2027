"""The game rules, advanced in fixed time steps. Knows nothing about drawing or input."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from zombieland import config
from zombieland.combat import Bullets, choose_targets
from zombieland.pathfinding import (
    FlowField,
    distance_field,
    lines_are_free,
    next_tiles,
    next_waypoints,
    spread_targets,
)
from zombieland.spatial import nearest, separation, touching
from zombieland.spawner import ZombieSpawner, spawn_humans
from zombieland.tilemap import (
    blocks_bullets_mask,
    squares_are_free,
    tile_centres,
    tiles_at,
    walkable_mask,
)
from zombieland.units import SOLDER, ZOMBIE, Units

STEP = 1 / config.SIM_TICK_RATE
# A unit covering less than this part of a step is blocked by an obstacle.
_STUCK_FRACTION = 0.1


@dataclass
class MoveOrder:
    """One RMB order; its units share the distance field. Arrays have a row per unit."""

    field: np.ndarray
    ids: np.ndarray
    targets: np.ndarray
    waypoints: np.ndarray

    def keep(self, mask: np.ndarray) -> None:
        """Drop the units for which the mask is False."""
        self.ids = self.ids[mask]
        self.targets = self.targets[mask]
        self.waypoints = self.waypoints[mask]


class Simulation:
    """The state of one game: time, units, bullets, selection and orders."""

    def __init__(self, tiles: np.ndarray, rng: np.random.Generator) -> None:
        """Raises SpawnError if the map has no base or no room for the starting units."""
        self.walkable = walkable_mask(tiles)
        self._blocks_bullets = blocks_bullets_mask(tiles)
        self.units = Units()
        self.bullets = Bullets()
        base_count = spawn_humans(tiles, self.units, rng)
        self.selection = np.empty(0, dtype=np.int64)  # ids of the selected humans
        self.orders: list[MoveOrder] = []
        self.move_direction = (0, 0)  # direct control of the selected humans
        self._rng = rng
        self._steps = 0
        self._unspent = 0.0
        self._flow = FlowField(self.walkable, self._human_tiles())
        self._spawner = ZombieSpawner(self.walkable, base_count)
        self._spawner.use_field(self._flow.field)

    @property
    def time(self) -> float:
        """Simulation time in seconds; the survival time once the game is over."""
        return self._steps * STEP

    @property
    def spawn_rate(self) -> float:
        """Zombies now appearing per second."""
        return self._spawner.rate(self.time)

    @property
    def over(self) -> bool:
        """True when no soldier or civilian is left."""
        return not len(self._humans())

    @property
    def alpha(self) -> float:
        """How far between the previous and the current step to draw, 0 to 1."""
        return self._unspent / STEP

    def advance(self, dt: float) -> None:
        """Run the steps due after dt seconds of real time. Does nothing once the game is over."""
        self._unspent = min(self._unspent + dt, config.MAX_CATCH_UP_STEPS * STEP)
        while self._unspent >= STEP and not self.over:
            self._unspent -= STEP
            self.step()

    def step(self) -> None:
        """Advance by one fixed step: everyone moves, bullets kill, zombies convert, soldiers fire."""
        units = self.units
        units.previous[: units.count] = units.position[: units.count]
        self._move_directly()
        for order in self.orders:
            self._follow(order)
        self._separate_humans()
        self.orders = [order for order in self.orders if len(order.ids)]

        if self._flow.update(self._human_tiles()):
            self._spawner.use_field(self._flow.field)
        self._move_zombies()
        self._spawner.spawn(units, self.time, STEP, self._rng)
        self._advance_bullets()
        self._convert_touched()
        self._shoot()
        self._steps += 1

    # Selection

    def humans_in_box(self, x1: float, y1: float, x2: float, y2: float) -> np.ndarray:
        """Ids of the soldiers and civilians touched by the box with these opposite corners."""
        half = config.UNIT_SIZE / 2
        low = np.array([min(x1, x2), min(y1, y2)]) - half
        high = np.array([max(x1, x2), max(y1, y2)]) + half
        humans = self._humans()
        position = self.units.position[humans]
        return self.units.id[humans[((position >= low) & (position <= high)).all(axis=1)]]

    def human_at(self, x: float, y: float, radius: float) -> np.ndarray:
        """Id of the human nearest to the point, or an empty array if none is in the radius."""
        humans = self._humans()
        distance = np.hypot(*(self.units.position[humans] - (x, y)).T)
        nearest = np.argsort(distance)[:1]
        return self.units.id[humans[nearest[distance[nearest] <= radius]]]

    def select(self, ids: np.ndarray, modify: bool = False) -> None:
        """Select these humans only. With modify, add them, or remove them if all are selected."""
        if not modify:
            self.selection = ids
        elif np.isin(ids, self.selection).all():
            self.selection = np.setdiff1d(self.selection, ids)
        else:
            self.selection = np.union1d(self.selection, ids)

    # Movement

    def order_move(self, x: float, y: float) -> None:
        """Send the selected humans to a place. Ignored if it isn't walkable."""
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

    def _humans(self) -> np.ndarray:
        """Current indices of all soldiers and civilians."""
        return np.flatnonzero(self.units.type[: self.units.count] != ZOMBIE)

    def _zombies(self) -> np.ndarray:
        """Current indices of all zombies."""
        return np.flatnonzero(self.units.type[: self.units.count] == ZOMBIE)

    def _human_tiles(self) -> np.ndarray:
        """[row, col] of the tile under each human."""
        return tiles_at(self.units.position[self._humans()])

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
        """Take these units out of their orders; step() removes the empty orders."""
        for order in self.orders:
            order.keep(~np.isin(order.ids, ids))

    def _move_directly(self) -> None:
        """Move the selection in move_direction, which cancels its orders."""
        direction = np.array(self.move_direction, dtype=float)
        if not direction.any() or not len(self.selection):
            return
        self._cancel_orders(self.selection)
        direction *= config.SOLDER_SPEED * STEP / np.hypot(*direction)
        movers = self.units.indices(self.selection)
        self._move(movers, np.broadcast_to(direction, (len(movers), 2)))

    def _follow(self, order: MoveOrder) -> None:
        """Move an order's units to their waypoints, then pick new ones or finish."""
        position = self.units.position
        movers = self.units.indices(order.ids)
        offsets = order.waypoints - position[movers]
        distance = np.hypot(offsets[:, 0], offsets[:, 1])
        reach = config.SOLDER_SPEED * STEP
        scale = reach / np.maximum(distance, reach)  # 1 when the waypoint is within reach
        before = position[movers]
        self._move(movers, offsets * scale[:, None])

        arrived = distance <= reach
        finished = arrived & (order.waypoints == order.targets).all(axis=1)
        # Being pushed aside can leave an obstacle in the way; then look for a new waypoint.
        moved = np.hypot(*(position[movers] - before).T)
        stuck = ~arrived & (moved < reach * _STUCK_FRACTION)
        turning = np.flatnonzero((arrived & ~finished) | stuck)
        if not len(turning) and not finished.any():
            return
        order.waypoints[turning] = next_waypoints(
            self.walkable, order.field, position[movers[turning]], order.targets[turning]
        )
        order.keep(~finished)

    def _separate_humans(self) -> None:
        """Push overlapping soldiers and civilians apart."""
        humans = self._humans()
        pushes = self._pushes(humans)
        pushed = pushes.any(axis=1)
        self._move(humans[pushed], pushes[pushed])

    def _pushes(self, indices: np.ndarray) -> np.ndarray:
        """This step's separation among the given units."""
        return separation(
            self.units.position[indices],
            config.UNIT_SIZE,
            config.SEPARATION_SPEED * STEP,
            config.SEPARATION_MAX_NEIGHBOURS,
        )

    def _move_zombies(self) -> None:
        """Move zombies towards their nearest human, keeping the crowd loose."""
        zombies = self._zombies()
        if not len(zombies):
            return
        position = self.units.position[zombies]
        offsets = self._zombie_goals(position) - position
        reach = config.ZOMBIE_SPEED * STEP
        distance = np.hypot(offsets[:, 0], offsets[:, 1])
        walk = offsets * (reach / np.maximum(distance, reach))[:, None]
        self._move(zombies, walk + self._pushes(zombies))

    def _zombie_goals(self, position: np.ndarray) -> np.ndarray:
        """The point each zombie should walk straight to now."""
        field = self._flow.field
        tiles = tiles_at(position)
        distance = field[tiles[:, 0] + 1, tiles[:, 1] + 1]
        goals = position.copy()  # zombies with no way to any human stand still

        # Cross into the next tile without crowding at its centre. The margin is wider than
        # needed to fit, so a zombie caught on a corner keeps moving sideways until it is free.
        walking = np.flatnonzero(distance > 0)
        corner = next_tiles(field, tiles[walking])[:, ::-1] * config.TILE_SIZE
        margin = config.UNIT_SIZE
        goals[walking] = np.clip(
            position[walking], corner + margin, corner + config.TILE_SIZE - margin
        )
        arrived = distance == 0
        goals[arrived] = tile_centres(tiles[arrived])

        # The field may be slightly out of date, so look a tile further than the chase range.
        close = (distance >= 0) & (distance <= 2 * config.ZOMBIE_CHASE_RANGE / config.TILE_SIZE + 1)
        close = np.flatnonzero(close)
        humans = self.units.position[self._humans()]
        chasing, prey = nearest(position[close], humans, config.ZOMBIE_CHASE_RANGE)
        chasing = close[chasing]
        direct = lines_are_free(self.walkable, position[chasing], humans[prey])
        goals[chasing[direct]] = humans[prey[direct]]
        return goals

    def _advance_bullets(self) -> None:
        """Move the bullets and remove the zombies they hit."""
        if not len(self.bullets.position):
            return
        zombies = self._zombies()
        hit = self.bullets.advance(self._blocks_bullets, self.units.position[zombies], STEP)
        self.units.remove(self.units.id[zombies[hit]])

    def _shoot(self) -> None:
        """Let every soldier who is ready fire at the nearest zombie they can see."""
        units = self.units
        soldiers = self._soldiers()
        ready = soldiers[units.cooldown[soldiers] <= 1e-9]  # allows for rounding errors
        if len(ready):
            self._fire(ready)
        cooling = soldiers[units.cooldown[soldiers] > 0]
        units.cooldown[cooling] -= STEP

    def _fire(self, ready: np.ndarray) -> None:
        """Shoot with the soldiers at these indices, if they have a target."""
        units = self.units
        zombies = self._zombies()
        firing, targets = choose_targets(
            self._blocks_bullets,
            units.position[ready],
            units.position[zombies],
            config.SOLDER_RANGE,
        )
        shooters = ready[firing]
        self.bullets.fire(units.position[shooters], units.position[zombies[targets]])
        # Time overdue counts towards the next shot, but waiting for a target doesn't.
        overdue = units.cooldown[shooters]
        units.cooldown[ready] = 0
        units.cooldown[shooters] = overdue + 1 / config.SOLDER_FIRE_RATE

    def _convert_touched(self) -> None:
        """Turn every human in contact with a zombie into a zombie."""
        units = self.units
        zombies = self._zombies()
        humans = self._humans()
        touched = touching(units.position[humans], units.position[zombies], config.UNIT_SIZE)
        converted = humans[touched]
        if not len(converted):
            return
        units.type[converted] = ZOMBIE
        ids = units.id[converted]
        self.selection = np.setdiff1d(self.selection, ids)
        self._cancel_orders(ids)

    def _move(self, indices: np.ndarray, deltas: np.ndarray) -> None:
        """Move units, testing each axis separately so that they slide along obstacles."""
        position = self.units.position[indices]
        for axis in (0, 1):
            moved = position.copy()
            moved[:, axis] += deltas[:, axis]
            free = squares_are_free(self.walkable, moved)
            position[free] = moved[free]
        self.units.position[indices] = position
