"""Scene interface and the scene stack."""
from __future__ import annotations

from collections.abc import Callable

import pygame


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
