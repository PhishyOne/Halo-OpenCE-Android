# Private Halo Frontier asset sources

Only the importer, placement data and credits are public. Models, textures,
collision tags and compiled playable caches remain private game data.

| Asset | Source and credit |
| --- | --- |
| Campaign vegetation and stock dependencies | Bungie/Gearbox original assets; Aerocatia's [halopc-restored r220](https://github.com/Aerocatia/halopc-restored/tree/r220) |
| Icefields Base scenery conversion (v7) | Matooba; original Bungie base, [HaloMaps 2117](https://www.halomaps.org/hce/detail.cfm?fid=2117) |
| Pelican Base | {WK}H guru and GSD Mapping Team, [HaloMaps 2255](https://www.halomaps.org/hce/detail.cfm?fid=2255) |
| Human Outpost V2 Updated | {XG}Noble 9, original model CAG Gonzo, [HaloMaps 6188](https://www.halomaps.org/hce/detail.cfm?fid=6188) |
| Blood Gulch Base scenery conversion | Modmaker343; original Bungie base, [HaloMaps 2106](https://www.halomaps.org/hce/detail.cfm?fid=2106) |
| Beam Structure | Katana, original Halo structure, [HaloMaps 3861](https://www.halomaps.org/hce/detail.cfm?fid=3861) |
| Pillbox | darkassassin14, [HaloMaps 5451](https://www.halomaps.org/hce/detail.cfm?fid=5451) |
| Covenant Base | guitarbullet, [HaloMaps 4136](https://www.halomaps.org/hce/detail.cfm?fid=4136) |

The private dependency acquisition pins the stock repository commit and
verifies Git blob SHA-1 for each downloaded tag, and records SHA-256 for
downloaded packs. Private reference repairs preserve provided geometry:

* Human Outpost's ladder shader points to `human_outpost`, not the absent
  `human_outpostv2` folder; `ladder^` is the provided shader_model tag.
* Beam Structure's `light large bright` stock shader is a
  shader_transparent_generic, not shader_transparent_chicago.
* Covenant Base's ladder bitmap resides in `scenery\\covenant_base\\bitmaps`,
  not the absent root `covenantbase\\bitmaps` directory.

The Human Outpost placement lowers its model origin by 1.3 m to put its
original entrance floor at ground level. Its bounding-centre offset is
also raised to 4.8 m inside the model so the buried origin does not disconnect
it from the map. The original conservative radius is retained. A first
walking test with an underground centre was a false positive. With the
centre corrected, native walking enters the actual west doorway and reaches
an inner wall 36 m farther in; a separate adjacent-wall control stops the
player near the outer wall. Both have zero deaths. Native approaches also entered
the Pelican, Covenant and Blood Gulch base collision without deaths. These
checks do not establish every stair, ladder, interior route or bot path.

Do not import custom globals, weapons or effects over the stock gameplay
set merely because a scenery pack or another cache includes them.

## Frontier v7 asset changes

The v7 survey removes Human Outpost and Pillbox placements. Icefields Base
reuses its supplied geometry, collision and materials. Four stale shader
references are repaired to the matching original Icefields/tutorial shader
tags; no custom globals or weapons are imported.

The 4,096 island-wide trees use original campaign pine and leafy geometry,
UVs and materials nearby, batched into the existing 66 static collision
objects. Far geometry uses crossed transparent renders of those original
trees. Each trunk has a stationary collision box; batched canopies do not
block players or vehicles. Another 360 trees remain individual stock scenery
with their original collision and LODs. This batching avoids exceeding CE's
100-entry scenery palette or 2,000-placement limits. Phone frame rate and
visual transitions remain acceptance checks, not results established by a
successful cache compile.

Frontier v8 additionally uses Bungie/Gearbox's original grass_field and
grass_small detail-object collections, plant fern, and shrub_small scenery
from the same pinned restored stock repository. Grass is compiled as native
BSP detail objects, not thousands of scenery/physics/network entities.
