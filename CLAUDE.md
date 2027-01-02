# ZombieLand

Top-down 2D survival game in Python and pygame: soldiers protect civilians from zombies in a tile-based city. The score is how long the humans last.

Two overriding requirements:
1. **Performance**: very large maps and very large unit counts.
2. **Map editor**: create new maps and edit existing ones.

**[A]** marks an assumption that was not in the user's spec. Build on it, but keep it in `config.py` where it is a value, and don't treat it as final.

## Stack and commands

- Python 3.13, `pygame`, `numpy`; `pytest` for tests [A]
- No `numba` for now. Add it only when `benchmark.py` shows that numpy alone misses the performance target, and only for the functions that cause it.
- Ask before adding any other dependency.

Target commands (keep them working once they exist):

```bash
pip install -r requirements.txt
python main.py                                  # main menu
python main.py --map maps/map_1.txt             # straight into the game
python main.py --edit --map maps/map_1.txt      # straight into the editor (without --map: new map)
python -m pytest                                # tests
python benchmark.py                             # performance measurement
```

## Structure [A]

```
main.py              the only entry point: arguments, window, main loop
benchmark.py         headless performance test
maps/map_1.txt       test map
maps/map_2.txt       bigger test map
zombieland/
  config.py          ALL constants
  tilemap.py         map load, save, validation, tile masks
  units.py           unit data (numpy arrays)
  spatial.py         spatial grid, neighbour queries
  pathfinding.py     zombie flow field, soldier paths
  combat.py          shooting, bullets, conversion to zombie
  spawner.py         unit placement, spawn rate
  simulation.py      simulation step, game over; no pygame import
  camera.py          pan, zoom, coordinate conversion
  renderer.py        map and unit drawing
  records.py         records table load and save; no pygame import
  ui.py              simple buttons, lists, text fields
  scenes/
    base.py          Scene interface and SceneManager
    menu.py          main menu, map selection
    records.py       records table screen
    game.py          game, including pause
    game_over.py     survival time, restart
    editor.py        map editor
tests/
```

The simulation must not depend on rendering or input, so it can be tested and benchmarked without a window. The game and editor scenes share `tilemap`, `camera` and `renderer`.

## Scenes

The game and the map editor are one application with one window and one main loop. Each mode is a scene.

- Every scene implements `handle_event(event)`, `update(dt)`, `draw(screen)`, plus `enter()` and `exit()` for setup and cleanup.
- `SceneManager` holds a stack of scenes. Scenes request `push`, `pop` or `replace`; the manager applies the change between frames, never in the middle of one.
- Only the top scene gets events and updates.
- Scenes don't import each other's internals. They pass data through constructor arguments, e.g. a map or the final time.
- Scenes stay thin: input and drawing only. Game rules belong in `simulation.py`.
- Release large data (chunk cache, unit arrays) in `exit()`.

Transitions:
- Menu -> Game (choose a map), Menu -> Editor (new or existing map), Menu -> Records, Menu -> quit
- Game -> Game over -> restart on the same map, or Menu
- Editor -> Game: test the current map, including unsaved changes, on a copy. Leaving the test or its game over screen returns to the editor with its state and undo history intact [A].
- Esc goes back to the previous scene; the editor first warns about unsaved changes [A].

## Constants (`config.py`)

No magic numbers in code. Distances are world pixels, times are seconds.

| Constant | Value | Meaning |
|---|---|---|
| `TILE_SIZE` | 10 | tile side, px |
| `UNIT_SIZE` | 3 | unit side, px |
| `SOLDER_SPEED` | 3 | px/s, soldiers and civilians |
| `ZOMBIE_SPEED` | 5 | px/s |
| `UNITS_NUMBER_SOLDER` | 10 | soldiers at start, per base |
| `SOLDER_SPAWN_RADIUS_MIN` / `_MAX` | 50 / 100 | radius from the base, px |
| `UNITS_NUMBER_CIVIL` | 10 | civilians at start, per base |
| `CIVIL_SPAWN_RADIUS_MIN` / `_MAX` | 0 / 50 | radius from the base, px |
| `ZOMBIE_SPAWN_RATE` | 1 | zombies/s at game start, per base |
| `ZOMBIE_SPAWN_RATE_GROWTH` | 1/120 [A] | added to the spawn rate every second, zombies/s, per base |
| `SOLDER_RANGE` | 80 [A] | firing range, px |
| `SOLDER_FIRE_RATE` | 1 [A] | shots/s |
| `BULLET_SPEED` | 200 [A] | px/s |
| `SEPARATION_SPEED` | 2 [A] | maximum push speed between units, px/s |
| `WINDOW_WIDTH` / `WINDOW_HEIGHT` | 1280 / 720 [A] | initial window size, screen px |
| `RECORDS_PER_MAP` | 10 [A] | entries kept in each map's records table |
| `SIM_TICK_RATE` | 30 [A] | simulation steps/s |

Zombies are faster than soldiers, so soldiers can't outrun them.

## Game flow

- There is no winning or losing. The game ends when every soldier and civilian has been turned into a zombie.
- The result is the survival time. Measure it in simulation time, so pauses and slow frames don't count.
- Show the running time during play. The end screen shows the final time, its place in the records table if it got one, and offers a restart [A].

### Records
- A table of the longest survival times, separate for each map, viewable from the menu and shown on the end screen.
- Each entry holds the time and the date [A]. Keep the best `RECORDS_PER_MAP`, longest first.
- Stored in `records.json` (in `.gitignore`), keyed by map file name and a hash of its contents, so an edited map starts a new table [A].
- Only finished games count. Quitting early or testing from the editor saves nothing [A].
- A missing file means an empty table. A corrupt file must not crash the game: rename it to `records.json.bak` and start fresh. Save through a temporary file and `os.replace`.

## Map

- Integer matrix in a text file, e.g. `maps/map_1.txt`: one matrix row per line, values separated by spaces [A], no header.
- Matrix position = tile position, value = `TYPE_ID`. In code: `tiles[row, col]`, i.e. `tiles[y, x]`, `dtype=uint8`.
- Size comes from the file. Never assume 50x50 or a square map.
- On load, reject uneven rows and unknown `TYPE_ID`s, giving the line number in the error.

| TYPE_ID | Type | Colour | Walkable | Bullets |
|---|---|---|---|---|
| 0 | Space | dark grey | yes | pass |
| 1 | Base | as Space in the game, red in the editor | yes | pass |
| 3 | Greenery | green | yes | pass |
| 5 | Water | blue | **no** | pass |
| 7 | Wall | grey between Space and Building | **no** | pass |
| 9 | Building | light grey | **no** | **blocked** |

Keep tile properties in one table. Game logic uses the `walkable` and `blocks_bullets` masks derived from it, never checks like `tile == 9`. Everything outside the map is non-walkable and blocks bullets.

**Bases:** the middle of each Base tile is the centre of the spawn radii for its own set of soldiers and civilians. Once the game has started, a Base tile works exactly like Space. A map can have any number of bases; starting a game on a map without one is a clear error [A].

**Test map `map_1.txt`:** 50x50 tiles, a city of 2x5 and 3x4 buildings (rotation allowed [A]) separated by streets, with some greenery and water [A]. Buildings don't touch, all walkable tiles are connected, one Base tile is in the middle, and both of its spawn radii contain free space.

**Test map `map_2.txt`:** 150 wide x 100 high, three bases, a large park, and a river crossed only by bridges of Space on the main streets. Its north-west corner is `map_1`. All walkable tiles are connected.

## Units

Common rules:
- No unit may enter or spawn on water or buildings. Check the unit's whole square, not just its centre.
- Units slide along obstacles (test the X and Y axes separately).
- Units gently push each other apart when they overlap, so crowds stay readable. It is a soft push limited by `SEPARATION_SPEED`, not a hard collision: units can still squeeze past each other.
  - Soldiers and civilians push each other alike [A].
  - No push between zombies and humans, so it can't prevent contact and conversion.
  - A push never moves a unit onto water, a building or outside the map.
- Diagonal movement is not faster: normalise the vector.
- Soldiers and civilians are controlled the same way, also together:
  - Several can be selected at once: LMB click selects one, LMB drag selects a box, Shift adds to or removes from the selection [A]. Selected units are visibly marked.
  - LMB click on empty ground clears the selection [A].
  - WSAD moves all selected units. With nothing selected, WSAD pans the camera instead.
  - RMB sends all selected units to the clicked place, avoiding obstacles. They spread over free positions around it instead of stacking on one point [A]. WSAD cancels the order [A].
- Soldiers and civilians spawn only where zombies can reach them from the map edge; otherwise the game could never end.

### Soldier (`SOLDER`), red
- Spawns randomly in a ring 50-100 px from its base.
- Every soldier, including unselected and moving ones [A], automatically shoots at the nearest zombie in range. Zombies hidden behind a building are skipped [A].
- Bullets hit only zombies. They pass through soldiers and civilians.

### Civilian (`CIVIL`), white
- Spawns randomly 0-50 px from its base.
- Stands still unless the player moves it. Doesn't shoot.

### Zombie (`ZOMBIE`), neon green
- Spawns randomly on walkable map-edge tiles from which humans are reachable.
- Spawning keeps accelerating: `rate(t) = (ZOMBIE_SPAWN_RATE + ZOMBIE_SPAWN_RATE_GROWTH * t) * NUMBER_OF_BASES`, with `t` in seconds and `NUMBER_OF_BASES` counted on the map at game start [A: linear growth]. Use an accumulator, so fractions carry over and several zombies can spawn in one step. There is no cap on zombie count [A].
- Moves towards the nearest soldier or civilian, avoiding obstacles. "Nearest" means shortest path, not straight line [A].
- Dies from a single bullet. There is no HP; the bullet is used up by the hit [A].
- Touching a soldier or civilian (squares in contact) turns them into a zombie on the spot. A converted unit loses its selection and orders.

## Controls [A except WSAD, RMB and multi-selection]

| Input | Game | Editor |
|---|---|---|
| LMB / LMB drag | select one / box select | paint tiles |
| Shift + LMB | add to / remove from selection | fill rectangle |
| RMB | move order | erase (type 0) |
| WSAD | move selected; pan camera if nothing is selected | pan camera |
| arrows / middle button | pan camera, always | pan camera |
| wheel | zoom | zoom |
| space | pause | - |
| Esc | back | back |
| F5 | - | test the current map |
| 1 / 2 / 3 / 4 / 5 / 6 | - | type 0 / 3 / 5 / 9 / 7 / 1 |
| Ctrl+S, Ctrl+Z / Ctrl+Y | - | save, undo / redo |

WSAD must not pan while Ctrl is held, so Ctrl+S only saves.

## Map editor

- New map of a given size, open existing, save, save as.
- Tile palette, drag painting without gaps on fast mouse movement, rectangle fill.
- Undo stores only the changed tiles, not copies of the whole map.
- Warn before discarding unsaved changes.
- Save through a temporary file and `os.replace`, so a crash can't destroy a map.

## Performance

Target [A]: a 2000x2000 tile map with 20,000 units at 60 FPS and 30 simulation steps/s.

**Data**
- Units are numpy arrays (position, type, cooldown), **not one Python object per unit**, and not `pygame.sprite.Sprite`.
- Preallocate arrays and double them when full. Remove by swapping with the last element. Indices are therefore not stable: store selection and orders by stable ID.

**Simulation**
- Fixed time step independent of FPS, with interpolation when drawing and a limit on catch-up steps.
- Find targets, contacts and units to push apart through the spatial grid. Never compare everyone with everyone.
- Zombies share one **flow field**: multi-source BFS from the tiles occupied by humans. Never run A* per zombie.
- Recompute the flow field only when a human changes tile or is converted, and no more often than a set interval. On large maps, spread the work over several steps.
- For an RMB order, compute one shared path field per group, not a separate search per unit.
- Check bullets along the whole segment they travel, so they can't skip over buildings or zombies.

**Rendering**
- Draw only what the camera sees.
- Prerender the map in chunks (e.g. 32x32 tiles) with an LRU cache. Never one surface for the whole map. Editing a tile refreshes only its chunk.
- Draw units with shared prepared surfaces and `Surface.blits()`. Call `convert()` on surfaces.
- When zoomed far out, use a simplified view instead of drawing every tile.

**Hot loops** (flow field BFS, target search, bullets)
- Write them as standalone functions that take only numpy arrays and numbers, with no objects, dicts or pygame types. Adding `@njit` later should then need little or no rewriting.

Measure first, then optimise. When changing a hot path, compare `benchmark.py` results before and after.

## Code rules

- English identifiers, keeping the spec's names (`SOLDER`, `CIVIL`, `ZOMBIE`).
- All in-game text is in English: menus, HUD, editor, error messages. No translation system.
- Never hard-code the window size. The window is resizable [A], so read the current size from the screen surface.
- Type hints on public functions.
- Randomness through a passed-in `numpy.random.Generator`, so seeded tests are repeatable.
- Spawning picks from a list of allowed positions, with no "retry until it fits" loops. No free space is a clear error.
- Test logic without a window: map load/save, spawning, spawn acceleration, collisions, bullet blocking (building yes, water and wall no), one-bullet kills, bullets passing through humans, separation, records, conversion, target choice, several bases, game over and survival time.

## Work order

1. `config`, `tilemap`, `map_1.txt`, scene manager, simple menu, camera and map rendering
2. Units, spawning, multi-selection and soldier movement
3. Flow field, zombie spawning, separation, conversion, game over, timer and records
4. Shooting
5. Map editor scene, including map testing
6. Large-map benchmark and optimisation; decide here whether `numba` is needed

After each stage the game must run and the tests must pass.

## Open questions

Don't settle these yourself; ask when they become relevant:
- Large maps: at 5 px/s a zombie needs over 33 minutes to walk from the edge of a 2000x2000 map to its centre. Should zombies spawn closer to the humans there?
- Should unit counts and spawn radii be set per map? For now they are global constants, applied to each base.
