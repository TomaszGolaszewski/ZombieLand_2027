"""End screen: survival time, records and restart."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

import pygame

from zombieland import config
from zombieland.records import add_record
from zombieland.scenes.base import ButtonScene, Scene
from zombieland.ui import draw_records, draw_text, format_time


class GameOverScene(ButtonScene):
    """Shows the result of a finished game and saves it in the records."""

    title = "Game over"

    def __init__(self, time: float, records_key: str, restart: Callable[[], Scene]) -> None:
        """restart makes the scene for another game on the same map."""
        super().__init__()
        self._time = time
        self._records_key = records_key
        self._restart = restart
        self._entries: list[dict] = []
        self._place: int | None = None

    def enter(self) -> None:
        """Save the result and create the buttons."""
        self.buttons.items = [
            ("Restart", lambda: self.manager.replace(self._restart())),
            ("Menu", self.manager.pop_to_first),
        ]
        try:
            self._entries, self._place = add_record(
                config.RECORDS_FILE, self._records_key, self._time, date.today().isoformat()
            )
        except OSError as error:
            self.message = f"You survived {format_time(self._time)}. Record not saved: {error}"

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the result above the buttons and the records below them."""
        super().draw(screen)
        if not self.message:
            result = f"You survived {format_time(self._time)}"
            if self._place is not None:
                result += f" - place {self._place + 1} on this map"
            draw_text(screen, result, (screen.get_width() // 2, config.MENU_MESSAGE_Y))
            draw_records(screen, self._entries, config.RECORDS_TOP, self._place)
