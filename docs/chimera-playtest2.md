# Chimera Playtest 2

Import the ZIP on the host through **Import Maps**. This updates Chimera
and keeps the separate Blood Gulch Basement installation intact.
Guests running v118 can accept **Replace** in the lobby.

## Downstairs supplies

| Additional pickups | Longest | The Yard |
| --- | ---: | ---: |
| Assault rifle | 2 | 2 |
| Plasma rifle | 2 | 2 |
| Pistol | 2 | 0 |
| Frag grenades | 4 | 2 |
| Plasma grenades | 4 | 2 |
| Medkits | 2 | 2 |

The original four shotguns stay. Each end of Longest has matching supplies.
One medkit is on the Yard's high gallery and one is on the lower floor,
both away from the central hill. Medkits have a 45-second respawn interval.
The other new pickups use 30 seconds. The existing match rules still apply,
so use a mode that enables map weapons for the first test.

## Rebuild

Use the extracted map from [Playtest 1](chimera-playtest1.md), retaining
the preview. The builder checks the exact input hash and requires a fresh
output file. Python and NumPy are sufficient for the map update.

```bash
mkdir -p pt2
OPENBLAS_NUM_THREADS=1 python3 tools/chimera_supplies.py pt1/chimera.map pt2/chimera.map
cp pt1/chimera.bmp pt2/chimera.bmp
(cd pt2 && zip -6 Halo-Chimera-Playtest-2.zip chimera.map chimera.bmp)
PYTHONPATH=tools python3 -m pytest -q tools/test_chimera{,_supplies}.py tools/test_map_splice.py tools/test_basement_cache_{damage,scopes,visuals}.py
```

Only the cache length, tag length, checksum and equipment count change in
the original bytes. The 26 appended rows refer to existing collections.
The new map SHA-256 is
`9758ea5af3bac1649c13ca13b2ec15f84c26191a54a278b3d0afa9eac83fc95d`.
The delivered ZIP also has a short README.

## Verification

- 47 focused Python tests passed. The finished-cache verifier checked
  floor height, wall and ledge clearance, spacing, game types, respawn
  timers and walkable links to the yard for every added pickup.
  The cache checker loaded and converted 2,480 tags without warnings.
  The same 39 undecodable sounds from Playtest 1 remain.
- The v118 Java importer updated a host from Playtest 1. Over local TCP,
  declining left the guest unchanged, accepting once transferred the exact
  new map, both machines kept Playtest 1 backups, and reconnecting sent no
  additional payload. The separate basement map was unchanged.
- Actual pickup visibility, timing, bot behavior and a physical hotspot match
  still need in-game verification.
