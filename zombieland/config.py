"""All game constants. Distances are world pixels, times are seconds."""
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = _ROOT / "maps"
RECORDS_FILE = _ROOT / "records.json"

# World
TILE_SIZE = 10
UNIT_SIZE = 3

# Units. Numbers, radii and spawn rates are for each base.
SOLDER_SPEED = 7  # also civilians
ZOMBIE_SPEED = 5
UNITS_NUMBER_SOLDER = 10
SOLDER_SPAWN_RADIUS_MIN = 50
SOLDER_SPAWN_RADIUS_MAX = 100
UNITS_NUMBER_CIVIL = 10
CIVIL_SPAWN_RADIUS_MIN = 0
CIVIL_SPAWN_RADIUS_MAX = 50
ZOMBIE_SPAWN_RATE = 1  # zombies/s at game start
ZOMBIE_SPAWN_RATE_GROWTH = 1 / 60  # zombies/s added every second
SEPARATION_SPEED = 2
SEPARATION_MAX_NEIGHBOURS = 8  # per unit and grid row; keeps very dense crowds cheap

# Zombie navigation
FLOW_FIELD_INTERVAL = 0.5  # minimum time between recomputations
FLOW_FIELD_WORK_PER_STEP = 50_000  # roughly tiles; bigger maps take several steps
ZOMBIE_CHASE_RANGE = 20  # within it, zombies walk straight at a human they can reach

# Move orders
ORDER_SPACING = 5  # distance between the places units of one group take
ORDER_DIRECT_RANGE = 200  # within it, units look for a straight way to their place

# Combat
SOLDER_RANGE = 80
SOLDER_FIRE_RATE = 1  # shots/s
BULLET_SPEED = 200

# Simulation and records
SIM_TICK_RATE = 30  # steps/s
MAX_CATCH_UP_STEPS = 5  # simulation steps in one frame; beyond it the game slows down
RECORDS_PER_MAP = 10

# Window
WINDOW_TITLE = "ZombieLand"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
MAX_FPS = 60

# Camera. TILE_SIZE * zoom must be a whole number of pixels, or 1 / a whole number.
ZOOM_LEVELS = (0.05, 0.1, 0.2, 0.5, 1, 2, 4)
ZOOM_DEFAULT = 1
CAMERA_PAN_SPEED = 600  # screen px/s

# Map rendering
CHUNK_TILES = 32
CHUNK_CACHE_PIXELS = 32_000_000  # about 128 MB at 32 bits per pixel

# Units and selection, screen px
UNIT_MIN_SCREEN_SIZE = 2
BULLET_SCREEN_SIZE = 2
SELECTION_MARKER_MARGIN = 2
SELECTION_CLICK_RADIUS = 8
DRAG_THRESHOLD = 5  # a shorter LMB drag counts as a click

# Colours
COLOR_OUTSIDE = (0, 0, 0)
COLOR_SPACE = (60, 60, 60)
COLOR_GREENERY = (50, 130, 50)
COLOR_WATER = (40, 90, 200)
COLOR_WALL = (120, 120, 120)
COLOR_BUILDING = (180, 180, 180)
COLOR_SOLDER = (230, 40, 40)
COLOR_CIVIL = (255, 255, 255)
COLOR_ZOMBIE = (57, 255, 20)
COLOR_BULLET = (255, 240, 150)
COLOR_SELECTION = (255, 220, 0)
COLOR_MENU_BACKGROUND = (25, 25, 30)
COLOR_TEXT = (235, 235, 235)
COLOR_HIGHLIGHT = (255, 220, 0)
COLOR_HUD_BACKGROUND = (25, 25, 30)
COLOR_ERROR = (255, 110, 110)
COLOR_BUTTON = (60, 60, 75)
COLOR_BUTTON_HOVER = (90, 90, 115)

# UI, screen px
FONT_SIZE = 32
TITLE_FONT_SIZE = 72
BUTTON_WIDTH = 360
BUTTON_HEIGHT = 48
BUTTON_GAP = 12
MENU_TITLE_Y = 90
MENU_MESSAGE_Y = 150
MENU_TOP = 190
HUD_Y = 24
HUD_MARGIN = 12
HUD_PAUSE_Y = 60
RECORDS_TOP = 340
RECORDS_ROW_HEIGHT = 34
RECORDS_COLUMN_WIDTH = 150
