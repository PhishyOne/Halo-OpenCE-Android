# Blood Gulch Basement Playtest 7

The default HUD's directional damage reference points to bitmap 1711. The
renderer takes a normalized sprite from that sheet and rotates it to each
edge. The previous 1024 × 512 sheet was four times the intended linear size.
The update uses 256 × 128 and retains both sequences, the original normalized
sprite bounds, color, timing and edge offsets. Earlier HUD and scope changes
stay intact. This is a map-only update.

Run `python3 tools/basement_cache_damage.py old.map bloodgulch_basement.map --report report.json`
with the extracted Playtest 6 map and the same NumPy and Pillow environment
as the previous HUD tool. The input SHA-256 is pinned. No game data is in git.

## Verification

- 23 focused asset-free tests passed. An independent comparison found all
  byte changes within the arrow image payload, width and height, image length
  and map checksum. Rebuilding reproduced the exact output. Scenario, geometry,
  collision, spawns, other HUD assets and existing tag handles are unchanged.
- The compiled cache checker loaded 2,480 tags without warnings and found no
  external resource requirements. The same 39 pre-existing undecodable sounds
  remain.
- A native QEMU/Mesa capture at 1074 × 480 with the v115 renderer reproduced
  the overlap, then showed all four indicators clear of the radar and score
  prompt. Disposable fixtures set a fixed spawn and activated all four HUD
  indicators together. No fixture modifications are in the delivery. This
  checks rendering only. A physical phone match is still needed.
- The v118 transfer harness upgraded Playtest 6 to 7 over local TCP with one
  approval, backup verification, launch validation and no repeat download in
  both Receive Maps and lobby preparation. Android dialog and actual hotspot
  play remain unverified.

The map is 108,258,136 bytes with SHA-256
`3f39bd98705561ee9b004128cfefe7f2029f2b05c3eab8ab2b2ee17bf450580a`.
The delivered ZIP is 31,210,862 bytes with SHA-256
`63e2eb3b9a4d8619017cb2340e420a6c30285ccdfc0cab130660740d7a87e30d`.
On v118 import the ZIP once on the host, then let guests choose **Replace**
when the lobby prepares the map. Keep the same playlist.
