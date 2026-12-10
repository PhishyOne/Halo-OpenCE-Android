# Blood Gulch basement private-map builder

Builds a separate self-contained CE map from pinned restored HEK tags. Stock
maps and the Android engine remain unchanged. Do not commit extracted tags,
compiled maps, or retail geometry to this repository.

Dependencies: Python 3, NumPy, SciPy, Reclaimer, Pillow; Invader-build for CE
cache compilation. Fetch the pinned private stock tag dependency closure with
`fetch_private_stock_tags.py` (see its `--help`).

```
python tools/bloodgulch_basement.py --tags PRIVATE/tags --output BUILD \
  --playtest --build-tag --route-fixture
invader-build -q -g custom -n -t BUILD/tags -t PRIVATE/tags \
  -o BUILD/bloodgulch_basement.map \
  levels/bloodgulch_basement/bloodgulch_basement
python -m pytest -q tools/test_map_splice.py tools/test_basement_objectives.py
```

The playtest profile includes physical climbable shafts in both original
bases, Longest below, connecting access tunnels, two sloping walk-in entrances,
safe CTF stands, six King hills, lower Slayer/King/Oddball starts, and two lower
shotguns. CTF starts remain upstairs. Input fonts are rebuilt from the included
licensed Overpass face. Geometry uses one conservative visibility cluster and
ambient lighting, so Android performance and appearance still need a playtest.

`basement_route.py` plans a capsule-sized lower-floor path from the serialized
BSP. `basement_runtime.py` drives ordinary inputs in an isolated unchanged i386
engine via QEMU; it never patches player position or collision. `--route-queries`
separately invokes the engine's complete bot surface search, using the verified
v112 fastcall ABI. A successful query proves a graph route, not autonomous bot
behavior. `--mode-smoke --variant king` uses a scenario spawn fixture to check a
loaded game; inspect its game.log for actual scoring. Each run needs an empty
work directory and the same survey/BSP as its fixture cache.

Qualification on the unchanged v112 i386 engine:

- Full shaft/access/Longest/opposite-shaft route: passed, frame 1915.
- Full down-ramp/Longest/opposite-up-ramp route: passed, frame 1634.
- Complete native bot searches: both base flag stands to the lower hill, and
  both lower rooms to each other, all passed.
- Five autonomous bots in a 100-second native host run: three started upstairs
  and reached the basement without a death; a bot held the lower King hill and
  scored. This tests one host, not a second physical Android client.
- Eighteen geometry/objective regression tests passed.

New collision faces carry the exact classifier plane ID assigned before
clipping and welding. Nearby parallel floor planes must not be inferred from
welded coordinates. Near-level corridor floors join the donor floor without
vertical navigation barriers. The sloping entrances end at the foot-height
room boundary and connect to level landings through its raised outer ledge.

For autonomous observation, `basement_bootstrap.py` writes private tag overrides
for a separate bootstrap cache. Compile that with its override directory first,
then the normal generated and private stock tags. Never ship these bootstrap
overrides in the playtest map. `basement_bot_smoke.py --help` documents the
bounded host run; it uses the engine's existing debug lobby, real network time
and loopback addresses, and saves the player/bot logs and a report. Fixture
aliases and ordinary inputs never change engine instructions or biped physics.

Android rendering/performance, a second hotspot client, and full CTF/Oddball
scoring still require the phone playtest.
