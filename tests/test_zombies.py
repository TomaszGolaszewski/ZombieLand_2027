import numpy as np
import pytest

from zombieland import config
from zombieland.pathfinding import FlowField, distance_field
from zombieland.simulation import Simulation
from zombieland.spatial import nearest, separation, touching
from zombieland.spawner import ZombieSpawner
from zombieland.tilemap import load_map, squares_are_free, tiles_at, walkable_mask
from zombieland.units import CIVIL, SOLDER, ZOMBIE, Units

MAP_1 = load_map(config.MAPS_DIR / "map_1.txt")
OPEN = np.zeros((50, 50), dtype=np.uint8)
OPEN[25, 25] = 1


def make(tiles=OPEN, humans=(), zombies=()):
    """A game with only the given units; humans are (type, x, y)."""
    simulation = Simulation(tiles, np.random.default_rng(0))
    units = simulation.units
    units.remove(units.id[: units.count].copy())
    for unit_type, x, y in humans:
        units.add(unit_type, np.array([[x, y]], dtype=float))
    if len(zombies):
        units.add(ZOMBIE, np.array(zombies, dtype=float))
    simulation._flow = FlowField(simulation.walkable, simulation._human_tiles())
    return simulation


def run(simulation, seconds):
    for _ in range(round(seconds * config.SIM_TICK_RATE)):
        simulation.step()


# Spatial queries


def test_spatial_queries_match_brute_force():
    rng = np.random.default_rng(3)
    points, others = rng.uniform(0, 60, (80, 2)), rng.uniform(0, 60, (50, 2)).round()
    points[:10] = others[:10] + (3, 0)  # exactly in contact
    offsets = others[None] - points[:, None]

    contact = (np.abs(offsets) <= 3).all(axis=2).any(axis=1)
    assert contact[:10].all() and not contact.all()
    np.testing.assert_array_equal(touching(points, others, 3), contact)

    distance = np.hypot(offsets[..., 0], offsets[..., 1])
    owners, found = nearest(points, others, 5)
    np.testing.assert_array_equal(owners, np.flatnonzero(distance.min(axis=1) <= 5))
    np.testing.assert_allclose(distance[owners, found], distance.min(axis=1)[owners])


def test_queries_without_units():
    some, none = np.ones((2, 2)), np.empty((0, 2))
    assert touching(some, none, 3).tolist() == [False, False]
    assert touching(none, some, 3).tolist() == []
    assert len(nearest(some, none, 3)[0]) == len(nearest(none, some, 3)[0]) == 0
    assert separation(none, 3, 1, 8).shape == (0, 2)


# Flow field


def test_flow_field_spreads_work_and_ends_up_exact(monkeypatch):
    monkeypatch.setattr(config, "FLOW_FIELD_WORK_PER_STEP", 1000)
    walkable = walkable_mask(MAP_1)
    flow = FlowField(walkable, np.array([[0, 0]]))
    first = flow.field
    interval = round(config.FLOW_FIELD_INTERVAL * config.SIM_TICK_RATE)
    moved = np.array([[49, 49], [0, 10]])
    updates = [flow.update(moved) for _ in range(interval + 60)]
    done = updates.index(True)
    assert done > interval  # more than one step of work
    assert updates.count(True) == 1  # nothing to recompute afterwards
    assert flow.field is not first
    np.testing.assert_array_equal(flow.field, distance_field(walkable, moved))


# Spawning


def test_spawning_accelerates(monkeypatch):
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE", 1)
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE_GROWTH", 1 / 120)
    spawner, units = ZombieSpawner(walkable_mask(MAP_1), 1), Units()
    spawner.use_field(distance_field(walkable_mask(MAP_1), np.array([[0, 0]])))
    rng = np.random.default_rng(0)
    counts = []
    for step in range(120 * 30):
        spawner.spawn(units, step / 30, 1 / 30, rng)
        if step % 1800 == 1799:
            counts.append(units.count)
    assert counts == pytest.approx([75, 180], abs=1)  # 60 + 15, then 90 + 15 more


def test_many_zombies_can_spawn_in_one_step():
    spawner, units = ZombieSpawner(walkable_mask(MAP_1), 1), Units()
    spawner.use_field(distance_field(walkable_mask(MAP_1), np.array([[0, 0]])))
    spawner.spawn(units, 0, 1000.5, np.random.default_rng(0))
    assert units.count == 1000
    assert squares_are_free(walkable_mask(MAP_1), units.position[:1000]).all()


def test_zombies_spawn_only_where_humans_can_be_reached():
    tiles = OPEN.copy()
    tiles[:, 40] = 9
    simulation = make(tiles, [(CIVIL, 205, 205)])
    simulation._spawner.use_field(simulation._flow.field)
    simulation._spawner.spawn(simulation.units, 0, 500, np.random.default_rng(0))
    spots = tiles_at(simulation.units.position[1 : simulation.units.count])
    assert len(spots) == 500
    assert ((spots == 0) | (spots == 49)).any(axis=1).all()
    assert (spots[:, 1] < 40).all()


# Movement


@pytest.mark.usefixtures("no_spawning")
@pytest.mark.parametrize("seed", range(3))
def test_zombies_reach_a_human_from_everywhere(seed, monkeypatch):
    rng = np.random.default_rng(seed)
    tiles = rng.choice(np.array([0, 5, 9], np.uint8), (30, 40), p=[0.7, 0.1, 0.2])
    tiles[10:20, 15:25] = 0  # room for the spawn
    tiles[:10, 20] = 0
    tiles[15, 20] = 1
    monkeypatch.setattr(config, "UNITS_NUMBER_SOLDER", 1)
    monkeypatch.setattr(config, "UNITS_NUMBER_CIVIL", 1)
    monkeypatch.setattr(config, "SEPARATION_SPEED", 1e-9)
    walkable = walkable_mask(tiles)
    human = np.array([205.0, 145.0])
    starts = rng.uniform(0, (400, 300), (400, 2))
    # Also start pressed against the tile borders, where corners are easiest to catch.
    starts[:300] = np.round(starts[:300] / 10) * 10 + rng.choice([-1.5, 1.5], (300, 2))
    starts = starts[squares_are_free(walkable, starts)]
    field = distance_field(walkable, tiles_at(human[None]))
    at = tiles_at(starts)
    starts = starts[field[at[:, 0] + 1, at[:, 1] + 1] >= 0]
    assert len(starts) > 80

    simulation = make(tiles, [(CIVIL, *human)], starts)
    monkeypatch.setattr(simulation, "_convert_touched", lambda: None)
    longest = field.max() * config.TILE_SIZE / config.ZOMBIE_SPEED * 1.5 + 5
    position = simulation.units.position[1 : simulation.units.count]
    for _ in range(int(longest)):
        run(simulation, 1)
        if (np.abs(position - human) <= config.UNIT_SIZE).all():
            break
    assert squares_are_free(walkable, position).all()
    assert (np.abs(position - human) <= config.UNIT_SIZE).all()


@pytest.mark.usefixtures("no_spawning")
def test_nearest_means_the_shortest_path():
    tiles = OPEN.copy()
    tiles[1:, 20] = 9  # the way around leads through the top row
    near_behind_wall, farther = (CIVIL, 215, 400), (CIVIL, 100, 400)
    simulation = make(tiles, [near_behind_wall, farther], [(190, 400)])
    run(simulation, 5)
    assert simulation.units.position[2, 0] < 170


@pytest.mark.usefixtures("no_spawning")
def test_zombie_speed():
    simulation = make(OPEN, [(CIVIL, 400, 205)], [(100, 205)])
    run(simulation, 10)
    assert simulation.units.position[1] == pytest.approx([150, 205])


# Separation


@pytest.mark.usefixtures("no_spawning")
def test_stacked_zombies_spread_out():
    simulation = make(OPEN, [(CIVIL, 480, 250)], [(100, 250)] * 5)
    run(simulation, 10)
    spots = simulation.units.position[1:6]
    gaps = np.abs(spots[:, None] - spots[None]).max(axis=2)
    assert gaps[~np.eye(5, dtype=bool)].min() > config.UNIT_SIZE * 0.8


def test_separation_is_limited_and_symmetric():
    push = separation(np.array([[10.0, 10], [11, 10], [30, 30]]), 3, 0.25, 8)
    assert push.tolist() == [[-0.25, 0], [0.25, 0], [0, 0]]


@pytest.mark.usefixtures("no_spawning")
def test_who_pushes_whom():
    simulation = make(
        OPEN,
        [(CIVIL, 100, 100), (SOLDER, 101, 100), (CIVIL, 200, 200), (CIVIL, 201, 200)],
    )
    run(simulation, 3)
    position = simulation.units.position
    for left, right in ((0, 1), (2, 3)):
        assert position[right, 0] - position[left, 0] > config.UNIT_SIZE * 0.95
        assert position[left, 0] < position[left, 1]  # both have moved

    simulation = make(OPEN, [(CIVIL, 100, 100)], [(101, 100)])
    simulation._separate_humans()
    assert simulation._pushes(np.array([1])).tolist() == [[0, 0]]


@pytest.mark.usefixtures("no_spawning")
def test_pushes_never_move_units_into_obstacles():
    tiles = OPEN.copy()
    tiles[:, 11] = 9
    tiles[:, 9] = 5
    crowd = np.random.default_rng(0).uniform((101.5, 100), (108.5, 130), (300, 2))
    simulation = make(tiles, [(CIVIL, 105, 400)], crowd)
    for _ in range(200):
        simulation.step()
        position = simulation.units.position[: simulation.units.count]
        assert squares_are_free(simulation.walkable, position).all()


# Conversion and the end of the game


@pytest.mark.usefixtures("no_spawning")
def test_contact_converts_and_clears_selection_and_orders():
    simulation = make(OPEN, [(SOLDER, 100, 100), (SOLDER, 300, 100)], [(103.2, 100)])
    first, second = simulation.units.id[:2].tolist()
    simulation.select(np.array([first, second]))
    simulation.order_move(300, 300)
    simulation.step()
    assert simulation.units.type[:3].tolist() == [ZOMBIE, SOLDER, ZOMBIE]
    assert simulation.units.position[0] == pytest.approx([100, 100], abs=0.2)
    assert simulation.selection.tolist() == [second]
    assert [order.ids.tolist() for order in simulation.orders] == [[second]]
    assert not simulation.over


def test_a_whole_game_ends_and_time_stops(monkeypatch):
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE", 20)  # enough to beat the soldiers soon
    simulation = Simulation(MAP_1, np.random.default_rng(0))
    steps = 0
    while not simulation.over:
        simulation.step()
        steps += 1
        assert steps < 600 * config.SIM_TICK_RATE
    units = simulation.units
    assert (units.type[: units.count] == ZOMBIE).all()
    assert squares_are_free(simulation.walkable, units.position[: units.count]).all()
    assert simulation.time == pytest.approx(steps / config.SIM_TICK_RATE)
    simulation.advance(1)
    assert simulation.time == pytest.approx(steps / config.SIM_TICK_RATE)
