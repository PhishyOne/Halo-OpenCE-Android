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

The original route passed at frame 1891 (63 seconds simulation) with no death:
base shaft down, access tunnel, Longest, opposite tunnel, shaft up, surface exit.
Final Android rendering, hotspot multiplayer and autonomous bots require the
phone playtest; never infer those from the desktop checks.

Playtest limitation (2026-12-09): the full human route passes, but engine
bot queries do not yet join both surface bases and the lower objective rooms.
Use human players for the basement acceptance run. Bots are not qualified.
