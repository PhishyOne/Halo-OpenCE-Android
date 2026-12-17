# Chimera Playtest 3 · Highline

The host imports the ZIP through **Import Maps**. Use **Chimera** as before.
A guest on v118 or newer can choose **Replace** when joining the lobby.
Run v119 on the host for the VIP behavior changes. The map is a separate download.

## First lap

Start a normal King of the Hill game. From the canyon, follow the cliff near
the Yard ramp. Three passes lead into an open quarry. The amber middle
pass climbs to the apron and descends to the new hill. Red and blue lead
to opposite ends. Cross the bowl or follow the ramps to the upper ridge.

The Yard hill remains in rotation as hill 6. CTF bases, old spawns and
Playtest 2 supplies stay in place. Highline adds ten non-CTF starts and
17 pickups including three medkits. Enable map pickups for the first test.

## Rebuild

Use your own extracted [Playtest 2](chimera-playtest2.md) map. The input hash
is checked. Run from the repository root with NumPy and Pillow installed.

```bash
mkdir pt3
OPENBLAS_NUM_THREADS=1 python3 tools/chimera_highline.py pt2/chimera.map pt3/chimera.map
python3 tools/highline_preview.py pt3/chimera.bmp
(cd pt3 && zip -6 Halo-Chimera-Playtest-3.zip chimera.map chimera.bmp)
PYTHONPATH=tools python3 -m pytest -q tools/test_chimera*.py tools/test_map_splice.py tools/test_basement_cache*.py
```

## Verification

The map SHA-256 is `1d9f2381a9c76c25c4a98b63e8be28457b7cdd1d47f92b23c96da5c6fed604a3`.
The native cache report recognized and loaded the file without warnings.
The serialized cache passed closed-edge, render, spawn and pickup checks,
including 4,844 route samples across both old and new areas. A local TCP
test used the launcher importer and lobby receiver with actual Playtest 2
and 3 bytes. Both old copies were retained and reconnect skipped a repeat
download. In-game sky, lighting, movement, bot routing and Android frame
rate still need a live match.
