import pygame

import main
from zombieland import config
from zombieland.scenes.base import Scene, SceneManager
from zombieland.scenes.game import GameScene
from zombieland.scenes.menu import MapSelectScene, MenuScene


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
    (tmp_path / "good.txt").write_text("0 3\n5 9\n")
    (tmp_path / "broken.txt").write_text("0 1\n")
    monkeypatch.setattr(config, "MAPS_DIR", tmp_path)
    manager = SceneManager()
    manager.push(MenuScene())
    manager.apply_changes()
    click(manager, "Play")
    click(manager, "broken")
    assert isinstance(manager.top, MapSelectScene)
    assert "line 1" in manager.top.message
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
