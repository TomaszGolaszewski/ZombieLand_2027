"""Camera: pan, zoom and conversion between world and screen coordinates."""
from __future__ import annotations

from zombieland import config


class Camera:
    """The visible part of the world: a centre point and one of the fixed zoom levels."""

    def __init__(self, world_width: float, world_height: float) -> None:
        """Start centred on a world of the given size in px."""
        self.world_width = world_width
        self.world_height = world_height
        self.x = world_width / 2  # world point shown in the middle of the viewport
        self.y = world_height / 2
        self.zoom: float = config.ZOOM_DEFAULT
        # The owner keeps this equal to the current screen size.
        self.viewport = (config.WINDOW_WIDTH, config.WINDOW_HEIGHT)

    @property
    def offset(self) -> tuple[int, int]:
        """Screen position of the world origin; whole pixels, so map chunks have no seams."""
        width, height = self.viewport
        return round(width / 2 - self.x * self.zoom), round(height / 2 - self.y * self.zoom)

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Convert a world position to screen pixels."""
        offset_x, offset_y = self.offset
        return x * self.zoom + offset_x, y * self.zoom + offset_y

    def screen_to_world(self, x: float, y: float) -> tuple[float, float]:
        """Convert a screen position to world pixels."""
        offset_x, offset_y = self.offset
        return (x - offset_x) / self.zoom, (y - offset_y) / self.zoom

    def pan(self, screen_dx: float, screen_dy: float) -> None:
        """Move the view by a distance in screen pixels; its centre stays on the map."""
        self.x = min(max(self.x + screen_dx / self.zoom, 0), self.world_width)
        self.y = min(max(self.y + screen_dy / self.zoom, 0), self.world_height)

    def zoom_at(self, steps: int, screen_x: float, screen_y: float) -> None:
        """Change the zoom level, keeping the world point under the cursor in place."""
        world_x, world_y = self.screen_to_world(screen_x, screen_y)
        level = config.ZOOM_LEVELS.index(self.zoom) + steps
        self.zoom = config.ZOOM_LEVELS[min(max(level, 0), len(config.ZOOM_LEVELS) - 1)]
        new_x, new_y = self.world_to_screen(world_x, world_y)
        self.pan(new_x - screen_x, new_y - screen_y)
