# Chimera Playtest 1

Chimera is a separate custom map built from Blood Gulch Basement Playtest 7.
The Yard is an original prison wing. It has two entrances in Longest and a
third route up a sloping tunnel to the canyon. The red entrance leads to
the high gallery, the blue entrance to the yard, and the green exit to the
surface. Two ramps and a landing connect the gallery and the yard. The map
adds eight starts, two pickups and a ball location. The first King of the
Hill zone is in the yard. The CTF bases stay in place.

## Build

Use an unmodified copy of the owner's Playtest 7 map. The builder rejects
other inputs, checks the output name and will only write a new file.
No cache or extracted tags are included here. The development environment
used Python 3.12, NumPy 2.3.5 and Pillow 13.0.0. Raw HEK tag import still
requires Reclaimer. This cache workflow does not.

```sh
mkdir -p out
OPENBLAS_NUM_THREADS=1 python3 tools/chimera.py bloodgulch_basement.map out/chimera.map
python3 tools/chimera_check.py out/chimera.map
python3 tools/chimera_preview.py out/chimera.bmp
(cd out && zip -6 Chimera.zip chimera.map chimera.bmp)
PYTHONPATH=tools python3 -m pytest -q tools/test_chimera.py tools/test_map_splice.py tools/test_basement_cache_{visuals,scopes,damage}.py
```

The ZIP for testers also includes a short README. The map SHA-256 is
`0993338e565a171c04d43a8e018d418d7a21cdbcc7ef185ab5a9778721e51b22`.

## Verification

- Repeated builds produced identical map bytes. All 43 focused tests passed.
- The cache checker loaded and converted 2,480 tags with no warnings or
  external map requirements. It reported the same 39 undecodable sounds
  as the base map.
- The verifier read the finished cache, checked closed collision rings,
  visibility coverage for 9,882 triangles and 1,054 route samples. The
  walkable surface graph connected both bases and all eight new starts
  to the yard. The game can still close paths around obstacles.
- The Android v118 Java importer installed the ZIP and preview beside
  Playtest 7 without changing the old map. On loopback TCP, lobby preparation
  transferred the map to a fresh guest, passed launch checks, matched the
  host byte for byte and requested no payload on the second join.

## First in-game checks

Import the ZIP on the host. Try stationary King of the Hill with bots.
Walk through both gates, return via the canyon and look for invisible
walls or dark ramps in both directions. Watch whether bots enter and leave
the yard. Rendering, actual movement, live bot decisions and physical
hotspot play remain unverified.
