"""Records table of one map."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pygame

from zombieland import config
from zombieland.records import load_records, map_key
from zombieland.scenes.base import ButtonScene
from zombieland.ui import draw_records


class RecordsScene(ButtonScene):
    """Shows the longest survival times on a map."""

    def __init__(self, map_name: str, tiles: np.ndarray) -> None:
        """Raises OSError if the records file can't be read."""
        super().__init__()
        self.title = f"Records: {Path(map_name).stem}"
        self._entries = load_records(config.RECORDS_FILE).get(map_key(map_name, tiles), [])

    def enter(self) -> None:
        """Create the Back button."""
        self.buttons.items = [("Back", self.manager.pop)]

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the button and the table."""
        super().draw(screen)
        draw_records(screen, self._entries, config.RECORDS_TOP)
