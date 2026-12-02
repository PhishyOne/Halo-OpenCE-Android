# Halo Royale gameplay baseline

Use PUBG: BATTLEGROUNDS as the reference for the battle royale loop. Players choose where to leave the transport, search for supplies after landing, and survive a shrinking play area. Evaluate Halo-specific additions against that experience. Echo 419 is our transport. [PUBG gameplay overview](https://pubg.com/en/game-info/overview)

## Echo 419 flight paths

The host chooses a straight crossing before anyone boards and announces which sides of the island Echo 419 will enter and leave. On the 8 km island, a route must span at least 7.2 km, which leaves at least 6.2 km between the opening of the ramp and the final jump. The route can skip Orchard Crossing. The pilot calls the village only if the flight actually passes nearby.

The host samples separated landing areas, varies the line between them, and extends it to the island edges. It checks that a full roster has room to land before accepting the crossing. A small map with insufficient reachable landing areas can use its authored fallback. The logged match seed reproduces the chosen route and the bot assignments.

## Bot drops

Players can read the flight path and decide whether to risk a busy settlement or take a quieter start. Give bots the same range of possible destinations. Nearby bots can contest the same clearing and building. Some places should be empty in any given small match.

Author clearings near indoor or outdoor supplies. Larger destinations can offer more clearings and attract more traffic. The host randomly selects reachable landing spots without replacement, varies the exit timing and leaves room between bodies.

## East Millworks

The east road leaves Orchard Crossing, crosses a 34 m bridge over the millrace, and passes six furnished mill buildings before continuing to East Farm. A side path joins both stairways of a buried shelter. Supplies are placed inside the mill, in the shelter storeroom and around loading piles. Nine woodlots break up the open ground. The water level and afternoon sky stay fixed. The Highlands revision adds rolling collision terrain, a tiled grass surface, shrubs, grass tussocks and scattered trees. Ground contacts use the original dirt and stone footstep materials.

Across the island, 36 clearings give the host 576 possible bot landing spots. The host places 57 pickups among 96 marked positions each round. The multiplayer scenario has three Warthogs, two Ghosts and one unplaced campaign Pelican which the host creates when the flight starts.

## Play East Millworks offline on Android

In Tools, choose **Import Maps** and select `East-Millworks-Highlands.zip`. Open **Offline Match → Bot Match**, select **East Millworks (Highlands)** as the map and choose **Elimination** for a one-life free-for-all. Choose **Slayer** to explore with respawns. Three bots make a small first match. Tap **Play**, then press **Jump** when Echo 419 announces the open drop zone. The end of the flight releases anyone still aboard.

Players and bots board empty-handed. Supplies placed before the flight stay on the island until claimed. Dropped gear follows the usual cleanup rules. In Elimination the five shrinking circles start after insertion. The upper-right map shows your position, the current circle and the next safe area. Tap it to open the island map. Hold a spot to pin a landing site or destination, then tap to close. A pink diamond marks your pin, an edge arrow points toward it when it is off-screen, and the upper-left HUD shows the straight-line distance in metres. Hold another spot to move the pin, or hold the diamond to clear it. Only your own HUD sees the pin. Watch the upper-left timer and the blue haze when outside the circle. Slayer keeps the island open for exploration.

## Build the multiplayer map

Generate a `royale_crossroads` cache with StageKit. Compile it with Invader's `invader-extract` and `invader-build` on PATH, Python with `reclaimer==2.11.2`, and a private Custom Edition tag set containing the campaign Pelican. The English Custom Edition release r220 of `halopc-restored` supplies the tested stock tags. The map embeds the resources it uses.

```sh
stagekit royale_crossroads ./millworks-stage.map
python3 tools/stagekit/royale_release.py \
  --geometry ./millworks-stage.map --tags /path/to/hek/tags \
  --sky 'sky\clear afternoon\clear afternoon' \
  --output ./custom_maps/east_millworks.map
```

The builder validates the source tag table, preserves the authored collision and placement markers, and checks that the compiled multiplayer cache contains the required stock and authored tags before replacing the destination. The source repository contains the island and builder. Keep the compiled map and retail tags local.

## Suit-assisted insertion and Highlands v2

The new island revision is `east_millworks_v2.map`. It raises the real BSP
collision ceiling to 900 m and flies Echo 419 at 500 m above the plain.
Existing imported island revisions remain usable: their flight stays below
their original collision ceiling. Jump leaves the craft. The normal movement
stick steers the suit; holding Crouch dives faster. A neutral stick brakes
horizontal movement. The default sink is about 12.8 m/s, with up to 50.3 m/s
of lateral control; continuous dive reaches about 36.6 m/s downward. From
500 m the model takes about 39 seconds to glide or 14 seconds to dive.
Touchdown restores ordinary movement and falling rules.

North Meadow adds six enterable buildings, roads and indoor supplies, bringing
the map to 21 furnished buildings, 120 loot markers and 75 seeded pickups.
Royale bots seek a gun before optional pursuits while safe to loot, use
occluded reachable positions when pressured, and approach the next safe
circle from their own side instead of converging on its center.

LAN hosts run the same insertion, loot and storm authority. Guests receive
the host route and circle, predict their own suit steering, and use host
aboard/falling flags. All peers require protocol 65. Handset performance
and physical hotspot acceptance must still be verified on the group phones.

## Halo Frontier v6

The user rejected the rural v5 art direction. v6 replaces the cottages,
crop fields and authored polygon trees with native Halo scenery. The map
uses Human Outpost, Pelican Base, Covenant Base, Blood Gulch Base, beam
structures and pillboxes, plus original campaign trees, rocks and shrubs.
The imported tags retain their models, shaders, LODs and collision. No raw
game assets are committed to this repository. See `halo_royale_assets.md`.

`island_frontier.py` owns the placement survey. `orchard.write_include(path,
style='halo')` emits its terrain/bridge fixture; the legacy style remains
the default for existing farm collision regression tests. CI's v103 export
explicitly selects Halo and writes the matching scenery JSON. Build the
private playable map using `royale_release.py --geometry geometry.map
--scenery scenery.json --tags PRIVATE_TAGS --sky 'sky\\clear afternoon\\clear afternoon'
--output east_millworks_v6.map`. Do not pair the Halo scenery manifest with
the old farm geometry. The Android minimap uses a separate generated v6
atlas; older map revisions keep their original atlas.

Supplies in this first asset integration are surveyed outdoors, clear of
imported walls. Indoor and underground loot, bot routing between floors,
entrance acceptance and phone rendering/performance remain separate gates.
The existence of a collision tag does not establish any of those gates.

## Highlands v5 (superseded visual experiment)

The v5 map keeps the surveyed terrain, 43 building interiors, earthworks,
240 loot markers, 1,480 tree positions and all 2,718 solid collision parts.
The triangle count stays below v4's 119,958. Trees have taller,
wider crowns and rounded broadleaf silhouettes; masonry, plaster, roofing and timber use 128-pixel materials
with complete mip chains. Static afternoon shade separates opposite walls
without adding runtime lights or triangles. Ground colors use the actual
terrain slope and height, with green lowlands and drier high ground.

Build the private cache as `east_millworks_v5.map`; v103 recognizes and labels
this revision. It remains separate from v4 for comparison and rollback.
The revised insertion camera orbits behind and above Echo 419, looking back
toward the aircraft with downward bias so the island stays below it. Looking
continues to orbit the ship; jumping restores the ordinary player camera.
Guests initialize against the host route once it arrives. Framing tests
cover sixteen flight directions, orbit input, map-edge clamping and exit.
Rendering and frame rate on a physical phone still require acceptance.

## Halo Frontier v7 / Android v104

After the v6 phone playtest, the v7 survey adds 4,096 evenly stratified native
trees across all 64 square-kilometre sectors plus 360 local grove trees.
Twenty-two connected road links produce 390 terrain-clipped segments
(45.7 km). Sixty-one surveyed roadside vehicle pads mix Warthogs and Ghosts;
seeded random placement is fixed in this map revision, not rerolled per round.
Supplies accompany the new pads. Ugly box outposts and pillboxes are removed;
22 native structures include Icefields, Blood Gulch, Pelican and Covenant
bases and beam structures. Original game assets remain private.

Use `royale_release.py` with the Halo geometry/scenery manifest and
`--forest-sprites PRIVATE_SPRITE_FOLDER --output east_millworks_v7.map`.
`forest_tags.py` keeps original mesh/material data nearby and uses private
renders of the same trees for far LODs. Trees share the authored collision
groups and 64 identity roots, preserving existing engine limits. The v7
minimap atlas is separate from the preserved v6 assets.

The storm is bright red and samples local terrain for its boundary. First
loot hold is 150 seconds; each closing duration is the greater of its phase
minimum and the time required to keep the fastest edge below its foot-travel
speed cap, including centre drift. Early phases allow eight seconds outside
before one raw damage point per second. Later phases use three or zero
seconds of grace and damage 2, 4, 7 and 12. Protocol 67 prevents mixed APKs
from projecting different circles from the same host snapshot. Everyone in
the LAN group needs v104.

Native cache/engine checks and phone visual/performance acceptance are
separate. More vehicles do not establish bots' off-road navigation, and
original building collision does not establish every floor or entrance.

## Frontier v8 / Android v105

The user explicitly rejected the exposure grace period. Remove it at every
phase and apply fractional damage from the next one-second pulse: 0.25,
0.5, 1.5, 4, 9, then 18 raw points per second. Closing speed caps and the
bright red terrain-following boundary remain. Shared semantics require
protocol68 and v105 on every phone.

The map has 97 dedicated br_gun_* locations: all 36 landing clearings and
61 roadside vehicle pads. They select only actual weapon palette entries;
generic supplies still use the mixed pool. The previous combined random
pool could provide ammo/health without a nearby gun. Native logs now report
both total pickups and actual weapons.

Original Halo grass_field/grass_small detail collections supply approximately
500,000 short-range tufts. Cells follow actual terrain, avoid building
footprints, roads, water and weapon pickup clearances, and retain native
fade distances. The packed data stays below five MiB; the largest conservative
camera window stays below4096 sprites versus the engine's4096-per-frame cap.
Original ferns/small shrubs bring native scenery placements to1213, below
the2000 object limit with66 collision groups. Trees, roads, bases and vehicle
locations retain the v7 layout; the v8 minimap reuses that exact road atlas.
Phone grass rendering/performance remains a separate acceptance check.

### Compact Android HUD (v106 follow-up)

The user reported huge health/shield bars and reticle before installing v105.
Royale overlay bars become two-thirds of their prior width/height (66x6
logical pixels versus99x9), with a smaller status panel. Aiming reticles on
Android become60% of their previous size, centred on the same aiming point
and retaining FOV projection scaling. Scope images/warning icons retain
their authored sizes. Network protocol68 and Frontier v8 remain compatible;
this is a client display change. The branch produces APK version106.
