import numpy as np
import pytest

from zombieland import config
from zombieland.pathfinding import distance_field
from zombieland.simulation import Simulation
from zombieland.spawner import SpawnError
from zombieland.tilemap import load_map, squares_are_free, walkable_mask
from zombieland.units import CIVIL, SOLDER

pytestmark = pytest.mark.usefixtures("no_spawning")

MAP_1 = load_map(config.MAPS_DIR / "map_1.txt")
OPEN = np.zeros((50, 50), dtype=np.uint8)
OPEN[25, 25] = 1


def make(tiles=MAP_1, seed=0):
    return Simulation(tiles, np.random.default_rng(seed))


def positions(simulation, unit_type):
    units = simulation.units
    return units.position[: units.count][units.type[: units.count] == unit_type]


def select_all(simulation):
    units = simulation.units
    simulation.select(units.id[: units.count][units.type[: units.count] == SOLDER])


def place(simulation, *points):
    """Put the first soldiers at the points and select them."""
    ids = simulation.units.id[: len(points)].copy()
    simulation.units.position[: len(points)] = points
    simulation.select(ids)


def assert_all_free(simulation):
    units = simulation.units
    assert squares_are_free(simulation.walkable, units.position[: units.count]).all()


# Spawning


@pytest.mark.parametrize("seed", range(20))
def test_humans_spawn_in_their_rings_without_overlap(seed):
    simulation = make(seed=seed)
    for unit_type, count, low, high in (
        (SOLDER, config.UNITS_NUMBER_SOLDER, 50, 100),
        (CIVIL, config.UNITS_NUMBER_CIVIL, 0, 50),
    ):
        spots = positions(simulation, unit_type)
        distance = np.hypot(*(spots - 255).T)
        assert len(spots) == count
        assert ((distance >= low) & (distance <= high)).all()
    assert_all_free(simulation)
    everyone = simulation.units.position[: simulation.units.count]
    gaps = np.abs(everyone[:, None] - everyone[None]).max(axis=2)
    assert gaps[~np.eye(len(everyone), dtype=bool)].min() >= config.UNIT_SIZE


def test_spawning_is_repeatable():
    np.testing.assert_array_equal(positions(make(), SOLDER), positions(make(), SOLDER))


def test_no_spawning_where_zombies_cannot_come():
    tiles = np.zeros((40, 40), dtype=np.uint8)
    tiles[18:23, 18:23] = 5
    tiles[19:22, 19:22] = 0  # an island in the middle
    tiles[20, 20] = 1
    spots = positions(make(tiles), CIVIL)
    assert (np.abs(spots - 205).max(axis=1) > 25).all()

    tiles[[2, -3], 2:-2] = tiles[2:-2, [2, -3]] = 9  # the whole centre walled in
    with pytest.raises(SpawnError, match="10 soldiers"):
        make(tiles)


def test_every_base_gets_its_own_units_and_zombies(monkeypatch):
    tiles = OPEN.copy()
    tiles[25, 28] = tiles[5, 45] = 1  # one close to the first base, one in a corner
    simulation = make(tiles)
    assert simulation.units.count == 3 * (config.UNITS_NUMBER_SOLDER + config.UNITS_NUMBER_CIVIL)
    civilians = positions(simulation, CIVIL).reshape(3, -1, 2)
    for group, base in zip(civilians, ([455, 55], [255, 255], [285, 255])):
        assert np.hypot(*(group - base).T).max() < config.CIVIL_SPAWN_RADIUS_MAX
    everyone = simulation.units.position[: simulation.units.count]
    gaps = np.abs(everyone[:, None] - everyone[None]).max(axis=2)
    assert gaps[~np.eye(len(everyone), dtype=bool)].min() >= config.UNIT_SIZE

    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE", 2)
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE_GROWTH", 0.1)
    simulation._steps = 10 * config.SIM_TICK_RATE
    assert simulation.spawn_rate == pytest.approx((2 + 0.1 * 10) * 3)


def test_a_map_without_a_base_is_an_error():
    with pytest.raises(SpawnError, match="no Base"):
        make(np.zeros((50, 50), dtype=np.uint8))


# Paths


def test_distance_field():
    walkable = np.array([[1, 1, 1], [0, 0, 1], [1, 0, 1]], dtype=bool)
    field = distance_field(walkable, np.array([[0, 0]]))
    assert field[1:-1, 1:-1].tolist() == [[0, 1, 2], [-2, -2, 3], [-1, -2, 4]]
    assert (field[[0, -1]] == -2).all() and (field[:, [0, -1]] == -2).all()


# Selection


def test_selection():
    simulation = make()
    place(simulation, (20, 20), (30, 20), (40, 20))
    a, b, c = simulation.selection
    assert simulation.humans_in_box(41, 25, 29, 15).tolist() == [b, c]
    assert simulation.human_at(22, 21, 8).tolist() == [a]
    assert simulation.human_at(20, 60, 8).tolist() == []

    simulation.select(np.array([a]))
    simulation.select(np.array([b]), modify=True)
    assert simulation.selection.tolist() == [a, b]
    simulation.select(np.array([b, c]), modify=True)
    assert simulation.selection.tolist() == [a, b, c]
    simulation.select(np.array([a]), modify=True)
    assert simulation.selection.tolist() == [b, c]
    simulation.select(simulation.human_at(20, 60, 8))
    assert simulation.selection.tolist() == []


# Direct movement


def test_diagonal_movement_is_not_faster_and_only_moves_the_selection():
    simulation = make(OPEN.copy())
    place(simulation, (100, 100))
    others = simulation.units.position[1 : simulation.units.count].copy()
    simulation.move_direction = (1, 1)
    for _ in range(config.SIM_TICK_RATE):
        simulation.step()
    moved = simulation.units.position[0] - 100
    assert moved == pytest.approx([config.SOLDER_SPEED / 2**0.5] * 2)
    np.testing.assert_array_equal(simulation.units.position[1 : len(others) + 1], others)


@pytest.mark.parametrize("obstacle", [5, 9])
def test_soldiers_slide_along_obstacles(obstacle):
    tiles = OPEN.copy()
    tiles[:, 12] = obstacle
    simulation = make(tiles)
    place(simulation, (118, 100))
    simulation.move_direction = (1, 1)
    for _ in range(100):
        simulation.step()
    x, y = simulation.units.position[0]
    assert 118.3 < x <= 120 - config.UNIT_SIZE / 2
    assert y > 105


def test_soldiers_stay_on_the_map():
    simulation = make()
    place(simulation, (2, 2))
    simulation.move_direction = (-1, -1)
    for _ in range(60):
        simulation.step()
    assert_all_free(simulation)


# Orders


@pytest.mark.parametrize("seed", range(6))
def test_ordered_soldiers_arrive_and_spread_out(seed):
    simulation = make(seed=seed)
    select_all(simulation)
    rng = np.random.default_rng(seed)
    row, col = rng.choice(np.argwhere(walkable_mask(MAP_1)))
    x, y = (np.array([col, row]) + rng.random(2)) * config.TILE_SIZE
    simulation.order_move(x, y)
    for _ in range(300 * config.SIM_TICK_RATE):
        simulation.step()
        assert_all_free(simulation)
        if not simulation.orders:
            break
    assert not simulation.orders
    for _ in range(3 * config.SIM_TICK_RATE):  # those pushed by passing soldiers settle
        simulation.step()
    spots = positions(simulation, SOLDER)
    assert np.hypot(*(spots - (x, y)).T).max() < 50
    gaps = np.abs(spots[:, None] - spots[None]).max(axis=2)
    assert gaps[~np.eye(len(spots), dtype=bool)].min() >= config.UNIT_SIZE * 0.95


def test_orders_to_impossible_places_are_ignored():
    tiles = OPEN.copy()
    tiles[:5, 5] = tiles[5, :6] = 9  # a closed corner
    simulation = make(tiles)
    select_all(simulation)
    for x, y in ((55, 20), (-5, 20), (20, 501), (20, 20)):
        simulation.order_move(x, y)
        assert not simulation.orders


def test_new_orders_and_direct_control_replace_an_order():
    simulation = make()
    select_all(simulation)
    everyone = simulation.selection
    simulation.order_move(5, 5)
    simulation.select(everyone[:4])
    simulation.order_move(495, 495)
    assert [len(order.ids) for order in simulation.orders] == [6, 4]
    simulation.select(everyone[3:])
    simulation.move_direction = (1, 0)
    simulation.step()
    assert [order.ids.tolist() for order in simulation.orders] == [everyone[:3].tolist()]


def test_soldiers_avoid_places_taken_by_others():
    simulation = make(OPEN.copy())
    place(simulation, (100, 100), (400, 400))
    first, second = simulation.selection
    simulation.select(np.array([first]))
    simulation.order_move(300, 400)
    simulation.select(np.array([second]))
    simulation.order_move(300, 400)
    targets = np.concatenate([order.targets for order in simulation.orders])
    assert np.abs(targets[0] - targets[1]).max() >= config.UNIT_SIZE


def test_civilians_are_controlled_like_soldiers():
    simulation = make(OPEN.copy())
    civilian = simulation.units.id[: simulation.units.count][
        simulation.units.type[: simulation.units.count] == CIVIL
    ][:1]
    index = simulation.units.indices(civilian)[0]
    simulation.units.position[index] = (100, 100)
    simulation.select(simulation.human_at(101, 100, 8))
    assert simulation.selection.tolist() == civilian.tolist()
    simulation.move_direction = (1, 0)
    simulation.step()
    assert simulation.units.position[index, 0] == pytest.approx(
        100 + config.SOLDER_SPEED / config.SIM_TICK_RATE
    )
    simulation.move_direction = (0, 0)
    simulation.order_move(110, 110)
    while simulation.orders:
        simulation.step()
    assert simulation.units.position[index] == pytest.approx([110, 110])


# Time


def test_frame_rate_does_not_change_the_result():
    results = []
    for frames in (15, 60, 144):
        simulation = make()
        select_all(simulation)
        simulation.order_move(5, 5)
        for _ in range(frames * 4):
            simulation.advance(1 / frames)
        while simulation.alpha > 0.5:  # a rounding error may hold back the last step
            simulation.advance(1e-6)
        results.append(positions(simulation, SOLDER))
    np.testing.assert_allclose(results[0], results[1])
    np.testing.assert_allclose(results[0], results[2])


def test_a_long_frame_runs_a_limited_number_of_steps():
    simulation = make()
    steps = []
    simulation.step = lambda: steps.append(1)
    simulation.advance(100)
    assert len(steps) == config.MAX_CATCH_UP_STEPS
