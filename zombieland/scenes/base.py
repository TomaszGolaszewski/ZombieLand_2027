"""Scene interface and the scene stack."""
from __future__ import annotations

from collections.abc import Callable

import pygame

from zombieland import config
from zombieland.ui import ButtonList, draw_text


class Scene:
    """enter() and exit() run when the scene joins and leaves the stack, not when it is covered."""

    manager: SceneManager

    def enter(self) -> None:
        """Set up; `manager` is already available."""

    def exit(self) -> None:
        """Clean up and release large data."""

    def handle_event(self, event: pygame.event.Event) -> None:
        """React to one input event."""

    def update(self, dt: float) -> None:
        """Advance by dt seconds of real time."""

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the whole frame."""


class ButtonScene(Scene):
    """A screen with a title, an error message and a list of buttons."""

    title = ""

    def __init__(self) -> None:
        """Start with no buttons; subclasses add them in enter()."""
        self.buttons = ButtonList([])
        self.message = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Go back on Esc; pass everything else to the buttons."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.pop()
        else:
            self.buttons.handle_event(event)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the title, the message and the buttons."""
        screen.fill(config.COLOR_MENU_BACKGROUND)
        middle = screen.get_width() // 2
        draw_text(screen, self.title, (middle, config.MENU_TITLE_Y), config.TITLE_FONT_SIZE)
        draw_text(screen, self.message, (middle, config.MENU_MESSAGE_Y), color=config.COLOR_ERROR)
        self.buttons.draw(screen)


class SceneManager:
    """Changes are only requested here; apply_changes() makes them between frames."""

    def __init__(self) -> None:
        """Start with an empty stack."""
        self._stack: list[Scene] = []
        self._changes: list[Callable[[], None]] = []

    @property
    def top(self) -> Scene | None:
        """The active scene, or None when the application should end."""
        return self._stack[-1] if self._stack else None

    def push(self, scene: Scene) -> None:
        """Request putting a scene on top of the current one."""
        self._changes.append(lambda: self._push(scene))

    def pop(self) -> None:
        """Request going back to the scene below."""
        self._changes.append(self._pop)

    def replace(self, scene: Scene) -> None:
        """Request swapping the top scene for another."""
        self.pop()
        self.push(scene)

    def pop_to_first(self) -> None:
        """Request going back to the bottom scene, the main menu."""
        self._changes.append(self._pop_to_first)

    def apply_changes(self) -> None:
        """Carry out the requests in order. Call it only between frames."""
        changes, self._changes = self._changes, []
        for change in changes:
            change()

    def _push(self, scene: Scene) -> None:
        """Put the scene on the stack and enter it."""
        scene.manager = self
        self._stack.append(scene)
        scene.enter()

    def _pop(self) -> None:
        """Remove the top scene, if any, and exit it."""
        if self._stack:
            self._stack.pop().exit()

    def _pop_to_first(self) -> None:
        """Remove every scene above the bottom one."""
        while len(self._stack) > 1:
            self._pop()
