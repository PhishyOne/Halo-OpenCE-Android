# Blood Gulch basement Playtest 5

The Playtest 4 phone screenshots still showed overlapping oversized health,
shield and ammo panels, an oversized weapon-swap diagram, sky through the
ladder, and very dark basement walls. This revision is a map update for the
existing qualified v115 APK. Keep the existing playlist.

## Changes

`tools/basement_cache_polish.py` accepts the SHA256-pinned Playtest 4 cache and
writes a fresh output. It requires NumPy and Pillow with the DDS encoder.

* Bake an additional half scale into 112 HUD placements that draw restored
  bitmaps with both 0x90 flags. The restored tagset supplies four-times-size
  HUD art; v115's converter combines independent scale requests into one half.
  The extra placement scale corrects panel, meter, overlay and reticle sizes
  without changing their anchors or the shared renderer.
* Message icons bypass placement conversion in `render_state_bitmap` and
  `hud_draw_bitmap_direct`. Downsample their five A8Y8 images fourfold in the
  existing allocations, retaining normalized sprite rectangles. Downsample the
  digits sheet twofold for the separate digit rendering path. Keep the rest of
  the HUD art at its original resolution.
* The ladder is an alpha-tested shader on the actual shaft collision wall.
  Its bump-map alpha previously discarded the spaces between rungs. Composite
  the original ladder over an existing metal panel, use opaque bump alpha,
  and regenerate both complete mip chains. Keep its dimensions, formats,
  geometry, collision and ladder flags.
* v115 uses directional fallback shading because this prototype has no baked
  lightmaps. Bias 6,031 underground, near-vertical render normals toward an
  upward fill and rebuild orthonormal tangent frames. Aboveground vertices,
  floor/ceiling normals, positions and UVs are untouched. This is a map-local
  preview shading treatment, not baked lighting; its specular response can
  differ. Physical collision normals are unchanged.

```sh
python tools/basement_cache_polish.py PLAYTEST4.map PLAYTEST5.map \
  --report polish.json
```

Input map SHA256:
`e315b05fa6b8add5db0c1f0487e0812fad183a1c846e09afd8dbc2bff239d776`.
Output map SHA256:
`af148409e61f813ba130afa74ab73c09496a241c0962f4906bebae2a33c23cbc`.
Both are 108,178,364 bytes. The output changes 491,391 byte positions within
the listed visual fields and existing image allocations, plus the checksum.

## Verification

* Existing geometry/objective/render/cache-repair suite: 27 passed.
* Cache recognition, embedded resource ranges, conversion and checksum pass.
  All 682 bitmap ranges and 951 sound ranges remain valid; no resource maps
  are needed. The 39 pre-existing undecodable sounds are unchanged.
* Independent compiled parse checks the original 8,995 surfaces, visibility
  bounds and winding. Byte comparison preserves all render positions/UVs,
  indices, collision, BSP/leaf/path data, placements and objective data.
  Every changed vertex frame is orthonormal and belongs to an underground wall.
* Actual unchanged qualified v115 Linux engine under QEMU/Mesa/OpenGL renders
  a 1074x480 comparison at identical camera inputs: compact HUD and clearer
  wall detail. One wall sample changes mean RGB 28.82 to 35.65; the sampled
  floor remains 94.46. This is a pixel measurement, not a global lighting gain.
* Native ladder view shows opaque metal behind the rungs. Native full-inventory
  shotgun prompt shows the compact swap diagram beside the action text.
  Disposable fixtures change scenario starts; the swap fixture also supplies
  two starting weapons. Those fixture changes are absent from the delivered map.
* Captures stop through the debugger and bounded process termination. They do
  not demonstrate a completed match, full traversal, every weapon/scope, Android
  performance, both shaft approaches, or a second hotspot client.

Earlier self-illumination and shared-texture experiments did not brighten the
target carved walls; neither experiment is in the delivered cache or tool.
No engine/APK rebuild, protocol change or paid CI dispatch is required for this
map/tool-only revision. Import the Playtest 5 ZIP through Tools / Import Maps on
each LAN phone, without unzipping. The v114+ importer keeps one rollback map.
