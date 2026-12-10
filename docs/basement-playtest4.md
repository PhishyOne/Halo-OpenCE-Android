# Blood Gulch basement Playtest 4

After installing v115 and reimporting Playtest 3, the user confirmed that the
latest screenshots still showed missing surfaces and an oversized HUD. These
are current defects; the earlier pair of screenshots had been from Playtest 2.

## Corrections

The collision-derived wall/floor/ceiling exporter copied air-facing collision
winding into render polygons. Halo draws clockwise fronts (`D3DCULL_CCW`), and
`structure_culling.c` uses `STRUCTURE_CULLING_FRONT_SIGN -1.0f`. Consequently,
895 new triangles have a geometric cross product strongly aligned with their
lighting normals and are culled from the intended side. Stock donor triangles
use the opposite winding. Reverse render vertices in `wall_render`, preserving
normals, UVs and collision. Reject strongly reversed fronts in the BSP validator.

Playtest 3 already corrected subcluster bounds. Its 8,995 surfaces remain
covered by 71 valid subclusters; bounds were not changed again.

Separately, 21 authored HUD bitmap tags contain scale flags `0x90`, but the
compiled cache stores zero. Restore those exact original bits, preserving other
flags. The existing CE converter handles bits 4 and 7 and now reports 113 HUD
placement rescalings, versus 32 before. No global HUD setting or APK patch is
needed. The rendered shield bar, radar, range digits and reticle shrink; this
comparison does not establish that every weapon panel or scope has been tested.

## Reproducible cache repair

`tools/basement_cache_visuals.py` patches a SHA256-pinned private map, validates
its CE layout/checksum and render ranges, then changes only triangle indices,
authored bitmap flags and the header checksum. The original stays untouched.
Use the matching restored source bitmap tags from the pinned tagset. No retail
assets or extracted geometry belong in this repository.

```sh
python tools/basement_cache_visuals.py ORIGINAL.map NEW.map \
  --tags /private/restored/tags --report visual-repair.json
```

Input map SHA256:
`a29c629adc62b54ff5327dcf2b69d4a85257fd4b9616622bb9316e47a03cda56`.
Output map SHA256:
`e315b05fa6b8add5db0c1f0487e0812fad183a1c846e09afd8dbc2bff239d776`.
Both are 108,178,364 bytes; only 1,823 byte positions differ. Collision, physics,
BSP/leaf/path data, material/vertex buffers, placements and objective data are
byte-for-byte unchanged. Output CE checksum: `b6f35e71`.

## Verification and limits

- 27 geometry/objective/render/cache-repair tests pass. Synthetic tests cover
  all room face directions, wrong fronts, missing visibility, wrong input hash,
  corrupt checksum, bad indices/pointers/ranges, exact change boundaries and
  an inert second repair.
- Independent Reclaimer parse: 8,995 surfaces, 71 valid subclusters, no strongly
  reversed fronts. Actual native culling diagnostics drop from 896 to one
  normal disagreement (the remaining weak stock triangle is untouched).
- Native `cache_file_report` accepts the final map without checksum warnings;
  all embedded bitmap/sound/model ranges pass and no resource maps are needed.
- Actual unchanged v115 i386 release under QEMU/Mesa/OpenGL renders the old
  beige void and the corrected textured corridor at identical camera inputs.
  Scenario starts are relocated only in disposable test copies, with checksum
  recalculated. Game instructions, object positions and physics are not patched.
  One paired view is inspected, at 640x480. Captures are bounded by debugger;
  termination needs a kill after its ordinary timeout, not a clean match exit.
- The distributed map retains its original starts. Physical Android rendering,
  complete traversal, scopes, respawn behavior and a second LAN client still
  require acceptance. The phone was offline, so no copy/install is claimed.

Keep the qualified v115 APK (source `11e1b9bb90271fad2af091b0eb75af28c46efaea`).
Import the new Playtest 4 ZIP on every LAN phone; explicit map replacement is
available in v114 and later. No APK rebuild/paid CI is needed for tool/map-only
changes. Visual acceptance takes priority over the queued Infection AI pass.
