import numpy as np
import pytest

from test_zombies import MAP_1, OPEN, make, run
from zombieland import config
from zombieland.combat import Bullets, choose_targets, first_obstacle
from zombieland.tilemap import blocks_bullets_mask
from zombieland.units import CIVIL, SOLDER, ZOMBIE

pytestmark = pytest.mark.usefixtures("no_spawning")


def zombie_count(simulation):
    units = simulation.units
    return int((units.type[: units.count] == ZOMBIE).sum())


def wall(tile, col=12):
    tiles = OPEN.copy()
    tiles[:, col] = tile
    return tiles


# Lines of fire


def test_first_obstacle_matches_dense_sampling():
    blocks = blocks_bullets_mask(MAP_1)
    rng = np.random.default_rng(0)
    starts = rng.uniform(0, 500, (600, 2))
    ends = starts + rng.uniform(-80, 80, (600, 2))
    ends[:100, 0] = starts[:100, 0]  # exactly vertical
    ends[100:200, 1] = starts[100:200, 1]
    along = np.linspace(0, 1, 4001)
    points = starts[:, None] + (ends - starts)[:, None] * along[:, None]
    tiles = np.floor(points / config.TILE_SIZE).astype(int)
    inside = ((tiles >= 0) & (tiles < 50)).all(axis=2)
    clipped = tiles.clip(0, 49)
    hit = ~inside | blocks[clipped[..., 1], clipped[..., 0]]
    expected = np.where(hit.any(axis=1), along[hit.argmax(axis=1)], np.inf)
    actual = first_obstacle(blocks, starts, ends)
    # Sampling may miss a corner that is cut by less than a sample.
    grazed = np.isinf(expected) & np.isfinite(actual)
    assert grazed.sum() <= 3
    np.testing.assert_allclose(actual[~grazed], expected[~grazed], atol=1e-3)
    assert 100 < np.isinf(actual).sum() < 500


def test_line_along_a_building_is_free():
    blocks = blocks_bullets_mask(wall(9))
    ends = np.array([[120.0, 400]])
    assert np.isinf(first_obstacle(blocks, np.array([[119.9, 10.0]]), ends - (0.1, 0))).all()


# Choosing targets


def test_targets_are_the_nearest_visible_zombies_in_range():
    blocks = blocks_bullets_mask(wall(9))
    hidden = np.stack((np.full(30, 131.0), np.linspace(90, 110, 30)), axis=1)
    zombies = np.concatenate((hidden, [[60.0, 100], [50.0, 100]]))
    shooters = np.array([[115.0, 100], [480, 480], [200, 100]])
    firing, targets = choose_targets(blocks, shooters, zombies, 80)
    assert firing.tolist() == [0, 2]
    assert targets[0] == 30
    assert targets[1] < 30


def test_range_limit():
    zombies = np.array([[180.5, 100.0]])
    blocks = blocks_bullets_mask(OPEN)
    assert len(choose_targets(blocks, np.array([[100.0, 100]]), zombies, 80)[0]) == 0
    assert len(choose_targets(blocks, np.array([[101.0, 100]]), zombies, 80)[0]) == 1


# Bullets


def test_one_bullet_kills_one_zombie():
    simulation = make(OPEN, [(SOLDER, 100, 100)], [(150, 100), (152, 100), (154, 100)])
    run(simulation, 0.5)
    assert zombie_count(simulation) == 2
    assert len(simulation.bullets.position) == 0


def test_fire_rate():
    simulation = make(OPEN, [(SOLDER, 100, 100)], [(170, 100)] * 9)
    simulation._move_zombies = lambda: None
    shots = []
    fire = simulation.bullets.fire
    simulation.bullets.fire = lambda origins, aims: (shots.extend(origins), fire(origins, aims))
    run(simulation, 5)
    assert len(shots) == 5 * config.SOLDER_FIRE_RATE


@pytest.mark.parametrize(("tile", "survivors"), [(9, 1), (5, 0), (3, 0)])
def test_only_buildings_stop_bullets(tile, survivors):
    blocks = blocks_bullets_mask(wall(tile))
    bullets = Bullets()
    bullets.fire(np.array([[100.0, 100]]), np.array([[150.0, 100]]))
    zombies, hits = np.array([[150.0, 100]]), 0
    for _ in range(30):
        hits += len(bullets.advance(blocks, zombies, 1 / 30))
    assert 1 - hits == survivors
    assert len(bullets.position) == 0


def test_soldiers_do_not_shoot_through_buildings_but_do_over_water():
    for tile, shots in ((9, 0), (5, 1)):
        simulation = make(wall(tile), [(SOLDER, 100, 100)], [(150, 100)])
        simulation.step()
        assert len(simulation.bullets.position) == shots


def test_bullets_pass_through_humans():
    simulation = make(
        OPEN, [(SOLDER, 100, 100), (CIVIL, 110, 100), (SOLDER, 120, 100)], [(170, 100)]
    )
    simulation.units.cooldown[2] = 100
    run(simulation, 0.5)
    assert zombie_count(simulation) == 0
    assert simulation.units.count == 3


def test_fast_bullets_skip_nothing():
    zombies, blocks = np.array([[150.0, 101.4]]), blocks_bullets_mask(OPEN)
    for offset in np.linspace(0, 7, 30):  # the zombie may be anywhere within one step's flight
        bullets = Bullets()
        bullets.fire(np.array([[100 + offset, 100.0]]), np.array([[150.0, 100]]))
        hits = sum(len(bullets.advance(blocks, zombies, 1 / 30)) for _ in range(20))
        assert hits == 1


def test_bullets_end_at_their_range_and_at_the_map_edge():
    blocks, nobody = blocks_bullets_mask(OPEN), np.empty((0, 2))
    bullets = Bullets()
    bullets.fire(np.array([[250.0, 250], [10, 250]]), np.array([[400.0, 250], [0, 250]]))
    bullets.advance(blocks, nobody, 1 / 30)
    bullets.advance(blocks, nobody, 1 / 30)
    assert len(bullets.position) == 1
    while len(bullets.position):
        assert bullets.position[0, 0] <= 250 + config.SOLDER_RANGE
        bullets.advance(blocks, nobody, 1 / 30)


def test_two_bullets_in_one_step_kill_two_zombies():
    bullets = Bullets()
    bullets.fire(np.array([[100.0, 100], [100, 100]]), np.array([[110.0, 100], [110, 100]]))
    zombies = np.array([[103.0, 100], [105, 100]])
    assert bullets.advance(blocks_bullets_mask(OPEN), zombies, 1 / 30).tolist() == [0, 1]


def test_selected_and_moving_soldiers_shoot():
    simulation = make(OPEN, [(SOLDER, 100, 100)], [(150, 130)])
    simulation.select(simulation.units.id[:1].copy())
    simulation.order_move(100, 200)
    run(simulation, 1)
    assert simulation.orders and zombie_count(simulation) == 0
