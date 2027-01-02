# Changelog

## [0.1.4] - 2027-01-02

### Added

- Added a Wall tile that stops units but lets bullets through.
- Added a Base tile, with soldiers and civilians spawning around each base.
- Added control of civilians, with the same selection, WASD movement, and right-click commands as soldiers.
- Added a second map (`map_2.txt`): a 150×100 city with three bases, a large park, and a river crossed by three bridges.

### Changed

- Changed maps to require at least one Base tile to be played, and added one to the middle of `map_1.txt`.
- Changed the zombie spawn rate to grow with the number of bases on the map.
- Changed civilians to be pushed apart from overlapping units like soldiers.

## [0.1.3] - 2027-01-01

### Added

- Added automatic shooting, with soldiers targeting the nearest visible zombie within range.
- Added bullets that kill zombies in one hit, pass through humans and over water, but are blocked by buildings.
- Added on-screen counters for zombies, soldiers, and civilians, along with the current zombie spawn rate.

## [0.1.2] - 2027-01-01

### Added

- Added zombies spawning at map edges at an increasing rate, following the shortest path to the nearest human.
- Added conversion of soldiers and civilians into zombies upon contact.
- Added smooth separation of overlapping units.
- Added a game over screen displaying survival time, records, and a restart option.
- Added per-map records tables accessible from the main menu.
- Added a survival timer and the ability to pause the game using the space bar.

## [0.1.1] - 2027-01-01

### Added

- Added soldiers and civilians spawning near the map centre in areas reachable by zombies.
- Added soldier selection by clicking or dragging a selection box, with Shift to add or remove soldiers from the selection.
- Added WASD controls for moving selected soldiers, with camera panning when no soldiers are selected.
- Added right-click movement commands with obstacle avoidance and automatic soldier distribution around the destination.
- Added an error message when a map lacks sufficient free space for the starting units.

## [0.1.0] - 2027-01-01

### Added

- Added a main menu and map selection screen with error handling for failed map loading.
- Added the `--map` command-line option to launch the game with a specified map.
- Added map loading with validation and line-numbered error messages.
- Added crash-safe map saving.
- Added a sample map (`map_1.txt`) featuring a 50×50 city with buildings, parks, and ponds.
- Added map navigation using WASD, arrow keys, or middle mouse button dragging.
- Added cursor-centered zooming with the mouse wheel.
- Added support for rendering maps up to 2000×2000 tiles, with simplified rendering at low zoom levels.
- Added support for window resizing.