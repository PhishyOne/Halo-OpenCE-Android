# Private Halo Frontier asset sources

Only the importer, placement data and credits are public. Models, textures,
collision tags and compiled playable caches remain private game data.

| Asset | Source and credit |
| --- | --- |
| Campaign vegetation and stock dependencies | Bungie/Gearbox original assets; Aerocatia's [halopc-restored r220](https://github.com/Aerocatia/halopc-restored/tree/r220) |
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
