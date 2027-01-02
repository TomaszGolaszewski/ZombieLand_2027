import numpy as np
import pygame
import pytest

from zombieland import config
from zombieland.camera import Camera
from zombieland.renderer import MapRenderer
from zombieland.tilemap import TILE_TYPES


def test_coordinates_round_trip():
    camera = Camera(500, 300)
    camera.pan(37, -21)
    assert camera.screen_to_world(*camera.world_to_screen(123, 45)) == pytest.approx((123, 45))


def test_zoom_keeps_the_point_under_the_cursor():
    camera = Camera(5000, 5000)
    before = camera.screen_to_world(900, 200)
    camera.zoom_at(1, 900, 200)
    assert camera.zoom == 2
    assert camera.screen_to_world(900, 200) == pytest.approx(before, abs=1)
    camera.zoom_at(100, 900, 200)
    assert camera.zoom == config.ZOOM_LEVELS[-1]


def test_pan_stays_on_the_map():
    camera = Camera(500, 300)
    camera.pan(-10_000, 10_000)
    assert (camera.x, camera.y) == (0, 300)


@pytest.mark.parametrize("zoom", config.ZOOM_LEVELS)
def test_every_zoom_level_draws_the_right_tiles(zoom):
    pygame.display.init()
    screen = pygame.display.set_mode((320, 200))
    tiles = np.random.default_rng(1).choice(np.array([0, 1, 3, 5, 7, 9], np.uint8), (70, 101))
    camera = Camera(1010, 700)
    camera.viewport = screen.get_size()
    camera.zoom = zoom
    renderer = MapRenderer(tiles)
    step = max(round(1 / (zoom * config.TILE_SIZE)), 1)
    for x, y in [(505, 350), (0, 0), (1010, 700), (333, 129)]:
        camera.x, camera.y = x, y
        renderer.draw(screen, camera)
        for sx, sy in np.random.default_rng(2).integers(0, (320, 200), (200, 2)).tolist():
            world_x, world_y = camera.screen_to_world(sx, sy)
            col = int(world_x // config.TILE_SIZE) // step * step
            row = int(world_y // config.TILE_SIZE) // step * step
            inside = 0 <= row < 70 and 0 <= col < 101
            expected = TILE_TYPES[int(tiles[row, col])].color if inside else config.COLOR_OUTSIDE
            assert screen.get_at((sx, sy))[:3] == expected
