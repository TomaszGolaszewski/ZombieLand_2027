import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pytest

from zombieland import config


@pytest.fixture(autouse=True)
def records_file(tmp_path, monkeypatch):
    """Keep the tests away from the player's records."""
    path = tmp_path / "records.json"
    monkeypatch.setattr(config, "RECORDS_FILE", path)
    return path


@pytest.fixture
def no_spawning(monkeypatch):
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE", 0)
    monkeypatch.setattr(config, "ZOMBIE_SPAWN_RATE_GROWTH", 0)
