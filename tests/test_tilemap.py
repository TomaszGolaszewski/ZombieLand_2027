import numpy as np
import pytest

from zombieland import config
from zombieland.pathfinding import UNREACHED, distance_field
from zombieland.tilemap import (
    MapError,
    blocks_bullets_mask,
    load_map,
    save_map,
    walkable_mask,
)


def components(mask):
    """Tile sets connected through sides or corners."""
    left = set(map(tuple, np.argwhere(mask).tolist()))
    while left:
        found, todo = set(), [left.pop()]
        while todo:
            row, col = todo.pop()
            found.add((row, col))
            near = {(row + r, col + c) for r in (-1, 0, 1) for c in (-1, 0, 1)} & left
            left -= near
            todo.extend(near)
        yield found


def test_save_and_load_keep_a_non_square_map(tmp_path):
    tiles = np.array([[0, 3, 5], [9, 0, 0]], dtype=np.uint8)
    path = tmp_path / "map.txt"
    save_map(path, tiles)
    loaded = load_map(path)
    assert path.read_text() == "0 3 5\n9 0 0\n"
    assert loaded.dtype == np.uint8
    np.testing.assert_array_equal(loaded, tiles)
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("0 0\n0 0 0\n", "line 2: expected 2 values, got 3"),
        ("0 0\n0 0\n0 8\n", "line 3: unknown TYPE_ID '8'"),
        ("0 x\n", "line 1: unknown TYPE_ID 'x'"),
        ("0 0\n\n0 0\n", "line 2: empty row"),
        ("\n", "empty"),
    ],
)
def test_bad_maps_are_rejected(tmp_path, text, message):
    path = tmp_path / "bad.txt"
    path.write_text(text)
    with pytest.raises(MapError, match=message):
        load_map(path)


def test_masks():
    tiles = np.array([[0, 1, 3, 5, 7, 9]], dtype=np.uint8)
    assert walkable_mask(tiles).tolist() == [[True, True, True, False, False, False]]
    assert blocks_bullets_mask(tiles).tolist() == [[False, False, False, False, False, True]]


def test_map_1():
    tiles = load_map(config.MAPS_DIR / "map_1.txt")
    assert tiles.shape == (50, 50)
    assert set(np.unique(tiles)) == {0, 1, 3, 5, 9}

    assert np.argwhere(tiles == 1).tolist() == [[25, 25]]

    shapes = set()
    for building in components(tiles == 9):
        rows, cols = zip(*building)
        shape = (max(rows) - min(rows) + 1, max(cols) - min(cols) + 1)
        assert len(building) == shape[0] * shape[1]
        shapes.add(tuple(sorted(shape)))
    assert shapes == {(2, 5), (3, 4)}

    # Flood fill through sides only: units can't squeeze between touching corners.
    walkable = walkable_mask(tiles)
    reached = np.zeros_like(walkable)
    reached[tuple(np.argwhere(walkable)[0])] = True
    for _ in range(tiles.size):
        grown = reached.copy()
        grown[1:] |= reached[:-1]
        grown[:-1] |= reached[1:]
        grown[:, 1:] |= reached[:, :-1]
        grown[:, :-1] |= reached[:, 1:]
        grown &= walkable
        if (grown == reached).all():
            break
        reached = grown
    assert (reached == walkable).all()

    centres = (np.argwhere(walkable) + 0.5) * config.TILE_SIZE
    distance = np.hypot(*(centres - 255).T)
    assert (distance < config.CIVIL_SPAWN_RADIUS_MAX).any()
    in_ring = (distance > config.SOLDER_SPAWN_RADIUS_MIN) & (
        distance < config.SOLDER_SPAWN_RADIUS_MAX
    )
    assert in_ring.any()


def test_map_2():
    tiles = load_map(config.MAPS_DIR / "map_2.txt")
    assert tiles.shape == (100, 150)
    assert (tiles == 1).sum() == 3
    walkable = walkable_mask(tiles)
    assert (distance_field(walkable, np.argwhere(walkable)[:1]) != UNREACHED).all()
