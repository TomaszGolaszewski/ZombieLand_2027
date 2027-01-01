import pygame

import main
from zombieland import config
from zombieland.scenes.base import Scene, SceneManager
from zombieland.scenes.game import GameScene
from zombieland.scenes.menu import MapSelectScene, MenuScene
from zombieland.tilemap import load_map


class LoggingScene(Scene):
    def __init__(self, name, log):
        self.name, self.log = name, log

    def enter(self):
        self.log.append(f"enter {self.name}")

    def exit(self):
        self.log.append(f"exit {self.name}")


def test_changes_wait_for_the_end_of_the_frame():
    log = []
    first, second, third = (LoggingScene(name, log) for name in "abc")
    manager = SceneManager()
    manager.push(first)
    assert manager.top is None
    manager.apply_changes()
    manager.push(second)
    assert manager.top is first
    manager.apply_changes()
    manager.replace(third)
    manager.apply_changes()
    assert manager.top is third
    manager.pop()
    manager.apply_changes()
    assert manager.top is first
    assert log == ["enter a", "enter b", "exit b", "enter c", "exit c"]


def click(manager, label):
    manager.top.draw(pygame.display.get_surface())
    rect = next(rect for rect, text, _ in manager.top.buttons._visible if text == label)
    manager.top.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)
    )
    manager.apply_changes()


def press_escape(manager):
    manager.top.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    manager.apply_changes()


def test_menu_to_game_and_back(tmp_path, monkeypatch):
    pygame.init()
    pygame.display.set_mode((800, 600))
    (tmp_path / "good.txt").write_text("0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n" * 30)
    (tmp_path / "small.txt").write_text("0 3\n5 9\n")
    (tmp_path / "broken.txt").write_text("0 1\n")
    monkeypatch.setattr(config, "MAPS_DIR", tmp_path)
    manager = SceneManager()
    manager.push(MenuScene())
    manager.apply_changes()
    click(manager, "Play")
    click(manager, "broken")
    assert isinstance(manager.top, MapSelectScene)
    assert "line 1" in manager.top.message
    click(manager, "small")
    assert "not enough free space" in manager.top.message
    click(manager, "good")
    assert isinstance(manager.top, GameScene)
    manager.top.update(0.1)
    manager.top.draw(pygame.display.get_surface())
    press_escape(manager)
    press_escape(manager)
    assert isinstance(manager.top, MenuScene)
    click(manager, "Quit")
    assert manager.top is None


def test_main_loop_runs_and_quits(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "--map", str(config.MAPS_DIR / "map_1.txt")])
    pygame.init()
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    main.main()
    assert not pygame.get_init()


def mouse(scene, kind, button, world):
    pos = tuple(round(value) for value in scene.camera.world_to_screen(*world))
    scene.handle_event(pygame.event.Event(kind, button=button, pos=pos))


def test_mouse_selects_and_orders():
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    scene = GameScene(load_map(config.MAPS_DIR / "map_1.txt"))
    scene.draw(screen)
    simulation = scene.simulation
    down, up = pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP

    mouse(scene, down, 1, (0, 0))
    mouse(scene, up, 1, (499, 499))
    assert len(simulation.selection) == config.UNITS_NUMBER_SOLDER

    mouse(scene, down, 3, (5, 5))
    assert len(simulation.orders[0].ids) == config.UNITS_NUMBER_SOLDER

    soldier = simulation.units.position[0]
    mouse(scene, down, 1, soldier)
    mouse(scene, up, 1, soldier)
    assert len(simulation.selection) == 1
    scene.draw(screen)
    corner = scene.camera.world_to_screen(*simulation.units.position[
        simulation.units.indices(simulation.selection)[0]])
    shown = {
        tuple(screen.get_at((round(corner[0]) + dx, round(corner[1]) + dy))[:3])
        for dx in range(-4, 5)
        for dy in range(-4, 5)
    }
    assert {config.COLOR_SOLDER, config.COLOR_SELECTION} <= shown

    mouse(scene, down, 1, (1, 1))
    mouse(scene, up, 1, (1, 1))
    assert len(simulation.selection) == 0


def test_wsad_moves_the_selection_or_pans(monkeypatch):
    pygame.init()
    pygame.display.set_mode((800, 600))
    scene = GameScene(load_map(config.MAPS_DIR / "map_1.txt"))
    pressed = dict.fromkeys(range(pygame.K_a, pygame.K_z + 1), False)
    pressed |= dict.fromkeys((pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN), False)
    pressed[pygame.K_d] = True
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: pressed)

    scene.update(0.1)
    assert scene.camera.x == 310
    scene.simulation.select(scene.simulation.units.id[:1])
    scene.update(0.1)
    assert scene.camera.x == 310
    assert scene.simulation.move_direction == (1, 0)

    monkeypatch.setattr(pygame.key, "get_mods", lambda: pygame.KMOD_CTRL)
    scene.update(0.1)
    assert scene.simulation.move_direction == (0, 0)
