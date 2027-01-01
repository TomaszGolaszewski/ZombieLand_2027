"""Simple UI widgets."""
from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache

import pygame

from zombieland import config


@lru_cache(maxsize=None)
def _font(size: int) -> pygame.font.Font:
    """The default font, loaded once per size."""
    return pygame.font.Font(None, size)


def draw_text(
    screen: pygame.Surface,
    text: str,
    center: tuple[int, int],
    size: int = config.FONT_SIZE,
    color: tuple[int, int, int] = config.COLOR_TEXT,
    background: tuple[int, int, int] | None = None,
) -> None:
    """Draw one line of text centred on a point."""
    surface = _font(size).render(text, True, color, background)
    screen.blit(surface, surface.get_rect(center=center))


def draw_hud_lines(
    screen: pygame.Surface, lines: list[tuple[str, tuple[int, int, int]]]
) -> None:
    """Draw (text, colour) lines in the top left corner, readable on any map."""
    y = config.HUD_MARGIN
    for text, color in lines:
        surface = _font(config.FONT_SIZE).render(text, True, color, config.COLOR_HUD_BACKGROUND)
        screen.blit(surface, (config.HUD_MARGIN, y))
        y += surface.get_height()


def format_time(seconds: float) -> str:
    """Minutes, seconds and tenths, e.g. 12:05.3."""
    tenths = int(seconds * 10 + 1e-6)  # the margin hides rounding errors such as 0.29999
    return f"{tenths // 600}:{tenths // 10 % 60:02}.{tenths % 10}"


def draw_records(
    screen: pygame.Surface, entries: list[dict], top: int, highlighted: int | None = None
) -> None:
    """Draw a records table: place, time and date in each row."""
    middle = screen.get_width() // 2
    if not entries:
        draw_text(screen, "No records yet", (middle, top))
    for index, entry in enumerate(entries):
        color = config.COLOR_HIGHLIGHT if index == highlighted else config.COLOR_TEXT
        y = top + index * config.RECORDS_ROW_HEIGHT
        cells = (f"{index + 1}.", format_time(entry["time"]), entry["date"])
        for column, text in enumerate(cells, start=-1):
            x = middle + column * config.RECORDS_COLUMN_WIDTH
            draw_text(screen, text, (x, y), color=color)


class ButtonList:
    """A centred column of buttons; the mouse wheel scrolls it when it doesn't fit."""

    def __init__(self, items: list[tuple[str, Callable[[], None]]]) -> None:
        """Take (label, action) pairs, listed from top to bottom."""
        self.items = items
        self._first = 0
        self._visible: list[tuple[pygame.Rect, str, Callable[[], None]]] = []

    def handle_event(self, event: pygame.event.Event) -> None:
        """Scroll on the wheel; run the action of a button clicked with LMB."""
        if event.type == pygame.MOUSEWHEEL:
            self._first -= event.y  # draw() keeps it in range
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == pygame.BUTTON_LEFT:
            for rect, _, action in self._visible:
                if rect.collidepoint(event.pos):
                    action()
                    return

    def draw(self, screen: pygame.Surface) -> None:
        """Lay the buttons out for the current screen size and draw those that fit."""
        width, height = screen.get_size()
        pitch = config.BUTTON_HEIGHT + config.BUTTON_GAP
        fitting = max((height - config.MENU_TOP) // pitch, 1)
        self._first = max(min(self._first, len(self.items) - fitting), 0)
        self._visible = []
        for index, (label, action) in enumerate(self.items[self._first : self._first + fitting]):
            rect = pygame.Rect(
                (width - config.BUTTON_WIDTH) // 2,
                config.MENU_TOP + index * pitch,
                config.BUTTON_WIDTH,
                config.BUTTON_HEIGHT,
            )
            self._visible.append((rect, label, action))
            hovered = rect.collidepoint(pygame.mouse.get_pos())
            color = config.COLOR_BUTTON_HOVER if hovered else config.COLOR_BUTTON
            pygame.draw.rect(screen, color, rect)
            draw_text(screen, label, rect.center)
