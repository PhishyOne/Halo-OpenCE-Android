"""Upgrade the owner's Chimera Playtest 1 in a new directory. No assets included."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from chimera import Cache, HIGH, LOW, axes, extract
from chimera_check import check

SOURCE = "0993338e565a171c04d43a8e018d418d7a21cdbcc7ef185ab5a9778721e51b22"
FIELD, STRIDE, ORIGINAL = 0x384, 144, 41
RIFLE, PLASMA, PISTOL = "assault rifle", "plasma rifle", "pistol"
FRAG, STICKY, KIT = "frag grenades", "plasma grenades", "powerup health pack"
# Collection, existing scenario row, and respawn period in seconds.
TEMPLATES = {RIFLE: (2, 30), PLASMA: (3, 30), PISTOL: (19, 30),
             FRAG: (11, 30), STICKY: (25, 30), KIT: (9, 45)}


def placements():
    # Keep the two ends balanced. Mirror in Longest's local coordinates.
    lane = LOW + .6
    for item, x, y, z in [(KIT, 123.4, -18.3, LOW), (PISTOL, 125.55, -17.35, LOW),
                          (RIFLE, 126.1, -10.6, lane), (PLASMA, 130.5, -7.6, HIGH),
                          (FRAG, 123.45, -16.9, LOW), (STICKY, 134.1, -10.45, lane)]:
        yield item, x, y, z
        yield item, 273.56-x, -23.66-y, z
    # Two distinct recovery points outside the central hill.
    yield from [(KIT, 128.95, 4.45, HIGH), (KIT, 148.7, 4.45, LOW),
                (RIFLE, 132.25, 2.6, HIGH), (PLASMA, 140.9, 8.15, HIGH),
                (PLASMA, 136.8, 3.6, LOW), (RIFLE, 145.55, 1.1, LOW),
                (STICKY, 131.85, 7.87, HIGH), (FRAG, 142., 5.8, LOW)]


def drops():
    for item, x, y, z in placements():
        offsets = (-.16, .16) if item in (FRAG, STICKY) else (0.,)
        for dx in offsets:
            yield item, np.array([x+dx, y, z+.05])


def describe(c, start, index, tags):
    p = start + STRIDE*index
    handle = c.u32(p+92)
    name, group, _ = tags[handle & 65535]
    if (group != 0x69746D63 or c.u32(p+80) != group or
            c.u32(c.instances + 32*(handle & 65535) + 12) != handle):
        raise ValueError("Invalid item collection reference")
    if struct.unpack_from("<4h", c.data, p+4) != (12, 0, 0, 0):
        raise ValueError("Expected all-games placement")
    return name.split("\\")[-1]


def build(data):
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("Expected unmodified Chimera Playtest 1")
    c = Cache(data)
    field = c.scenario + FIELD
    n, start = c.block(field, STRIDE, c.ptr)
    if n != ORIGINAL or start + n*STRIDE != len(data) or c.tag+c.tag_size != len(data):
        raise ValueError("Equipment block must end the cache")
    tags = list(c.tags())
    basis = axes(extract(c)[0])
    for item, point in drops():
        template, seconds = TEMPLATES[item]
        if describe(c, start, template, tags) != item:
            raise ValueError("Wrong source collection")
        p = start + template*STRIDE
        row = c.data[p:p+STRIDE]
        struct.pack_into("<h", row, 14, seconds)
        struct.pack_into("<3f", row, 64, *(point @ basis))
        c.data.extend(row)
        n += 1
    if n > 200 or 0x40440000 + len(c.data)-c.tag > c.bsp_address:
        raise ValueError("Equipment or tag capacity exceeded")
    c.tag_size = len(c.data)-c.tag
    for off, value in [(8, len(c.data)), (20, c.tag_size), (field, n)]:
        struct.pack_into("<I", c.data, off, value)
    struct.pack_into("<I", c.data, 100, c.checksum())
    return bytes(c.data)


def verify(original, output):
    if hashlib.sha256(original).hexdigest() != SOURCE:
        raise ValueError("Unexpected baseline")
    c = Cache(output)
    field = c.scenario + FIELD
    n, start = c.block(field, STRIDE, c.ptr)
    prefix = bytearray(output[:len(original)])
    for off in (8, 20, 100, field):
        prefix[off:off+4] = original[off:off+4]
    if (prefix != original or n != ORIGINAL+26 or start+n*STRIDE != len(output)
            or c.tag+c.tag_size != len(output)):
        raise ValueError("Unexpected cache changes")
    basis = axes(extract(c)[0])
    tags = list(c.tags())
    occupied = []
    for off, stride, delta, count in [(0x354,52,0,None), (0x378,148,0,None), (FIELD,STRIDE,64,ORIGINAL)]:
        total, p = c.block(c.scenario+off, stride, c.ptr)
        for i in range(count or total):
            occupied.append(np.array(struct.unpack_from("<3f", output, p+i*stride+delta)))
    summary = {"Longest": Counter(), "Yard": Counter()}
    for i, (expected, xyz) in enumerate(drops(), ORIGINAL):
        item = describe(c, start, i, tags)
        p = start+i*STRIDE
        world = np.array(struct.unpack_from("<3f", output, p+64))
        local = world @ basis.T
        if (not np.allclose(local, xyz, atol=2e-5, rtol=0) or item != expected or
                struct.unpack_from("<h", output, p+14)[0] != TEMPLATES[item][1]):
            raise ValueError(("Unexpected pickup", i))
        if np.min(np.linalg.norm(np.array(occupied)-world, axis=1)) < .65:
            raise ValueError(("Near an objective, existing pickup or spawn", i))
        summary["Yard" if local[1] > 0 else "Longest"][item] += 1
    result = check(c, first_pickup=ORIGINAL)
    result.update(added=summary, sha256=hashlib.sha256(output).hexdigest())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.name != "chimera.map":
        parser.error("Output must be named chimera.map")
    original = args.source.read_bytes()
    result = build(original)
    report = verify(original, result)
    with args.output.open("xb") as f:
        f.write(result)
    print(json.dumps(report, indent=2))
