# Blood Gulch basement Playtest 6

The user reported giant friend arrows and scope masks, with sniper side ticks
far to the left. This map-only update retains Playtest 5 and needs v115 or newer.
Install v117 separately for the co-op recovery and menu confirmation changes.

`tools/basement_cache_scopes.py` accepts only the SHA256-pinned Playtest 5 map
extracted from the delivered ZIP. Its direct waypoint sheet and four fullscreen/
split-screen pistol/sniper masks are physically quarter-sized with both A8Y8
channels filtered together. Normalized sprite bounds and bitmap flags remain
unchanged. Existing raw allocations are retained; no resource moves.

A new center-anchored HUD child draws the sniper's two scope side panels and
two scope-only numeric readouts. The original sniper HUD retains its corner
anchor, ammunition static/meter, crosshairs and screen effects. The child retains
the old parent; the original HUD points to the child. This fixes wide-screen
alignment without fixed screen-offset guesses or a global renderer change.
One visual tag and a relocated tag index are appended; every existing handle,
metadata pointer, shader reference and map name stays valid.

The final map is 108,258,136 bytes, SHA256
`d1d1c22e7bcb41cc80b4ce603be17ef8eb30c2c52a3aedf337c0e3cace80e758`.
The ZIP is 30,851,542 bytes, SHA256
`2b57235ef4d39617600dc31cb1b671dacf895018f4b1d15747129d9652131661`.
Scenario, model and complete BSP bytes match the delivered Playtest 5 exactly.
All 2,479 existing tag handles are unchanged; the visual child is index 2,479.
The deterministic tool reproduces the exact map hash.

Sixteen asset-free resize/anchor/cache regression checks pass. Independent
compiled cache identification, load, embedded resources and bounds checks pass
without warnings; the same 39 pre-existing undecodable sounds remain. Native
OpenGL/QEMU/Mesa at 1074x480 loads all 2,480 tags and renders the compact sniper
mask with both side ticks aligned, and the compact centered pistol mask. Render
fixtures change starts/equipment only in disposable copies; shipped scenario
bytes remain unchanged. Captures use a bounded debugger and stop, not a finished
match. The baseline capture used the retained development map, whose sniper HUD
metadata and static/number/crosshair blocks were independently checked equal to
the delivered Playtest 5; it is not falsely presented as an exact ZIP fixture.

Physical phone performance, both sniper zoom steps, moving friend markers,
full traversal and a second hotspot client remain acceptance checks. Import
this ZIP directly through Tools > Import Maps on every LAN phone; replace the
existing bloodgulch_basement map and keep the current playlist. Do not unzip.
