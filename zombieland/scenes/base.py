"""Scene interface and the scene stack."""
from __future__ import annotations

from collections.abc import Callable

import pygame


class Scene:
    """enter() and exit() run when the scene joins and leaves the stack, not when it is covered."""

    manager: SceneManager

    def enter(self) -> None:
        pass

    def exit(self) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, screen: pygame.Surface) -> None:
        pass


class SceneManager:
    """Changes are only requested here; apply_changes() makes them between frames."""

    def __init__(self) -> None:
        self._stack: list[Scene] = []
        self._changes: list[Callable[[], None]] = []

    @property
    def top(self) -> Scene | None:
        return self._stack[-1] if self._stack else None

    def push(self, scene: Scene) -> None:
        self._changes.append(lambda: self._push(scene))

    def pop(self) -> None:
        self._changes.append(self._pop)

    def replace(self, scene: Scene) -> None:
        self.pop()
        self.push(scene)

    def apply_changes(self) -> None:
        changes, self._changes = self._changes, []
        for change in changes:
            change()

    def _push(self, scene: Scene) -> None:
        scene.manager = self
        self._stack.append(scene)
        scene.enter()

    def _pop(self) -> None:
        if self._stack:
            self._stack.pop().exit()
