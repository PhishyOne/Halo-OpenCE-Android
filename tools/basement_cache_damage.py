"""Correct the directional damage sprites in the user's Playtest 6 cache."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from basement_cache_visuals import Cache
from basement_cache_scopes import resize

SOURCE_SHA256 = 'd1d1c22e7bcb41cc80b4ce603be17ef8eb30c2c52a3aedf337c0e3cace80e758'
ARROWS = r'ui\hud\bitmaps\combined\hud_damage_arrows'


def arrow_meta(cache):
    tags = list(cache.tags())
    hud, = (meta for name, group, meta in tags if (name, group) == (r'ui\hud\default', 0x68756467))
    # hud_unit.c reads the bitmap reference at hud_globals + 0x310 + 0x28.
    handle = cache.u32(hud + 0x338 + 12)
    index = handle & 0xffff
    if index >= len(tags) or cache.u32(cache.instances + index * 32 + 12) != handle:
        raise ValueError('Invalid indicator reference')
    name, group, meta = tags[index]
    if (name, group) != (ARROWS, 0x6269746d) or not meta:
        raise ValueError('Unexpected indicator bitmap')
    if cache.block(meta + 84, 64, cache.ptr)[0] != 2:
        raise ValueError('Expected full and split-screen arrow sequences')
    return meta


def polish(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Expected the Playtest 6 SHA256')
    c = Cache(source)
    meta = arrow_meta(c)
    count, record = c.block(meta + 96, 48, c.ptr)
    if count != 1 or struct.unpack_from('<2H', source, record + 4) != (1024, 512):
        raise ValueError('Unexpected arrow dimensions')
    raw = c.u32(record + 24)
    # The registration fields are already zero. No sprite bounds, offsets,
    # color, timing, other bitmaps, scenario or geometry may be edited.
    allowed = {(record + 4, 4), (record + 16, 4), (record + 28, 4), (raw, 256 * 128 * 2)}
    def write(offset, value):
        if (offset, len(value)) not in allowed:
            raise ValueError('Unexpected damage HUD write')
        c.range(offset, len(value))
        c.data[offset:offset + len(value)] = value
    report = resize(c, meta, write)
    struct.pack_into('<I', c.data, 0x64, c.checksum())
    verified = Cache(c.data)
    if arrow_meta(verified) != meta or verified.count != c.count:
        raise ValueError('Indicator tag changed identity')
    output = bytes(c.data)
    report.update(source_sha256=SOURCE_SHA256, sha256=hashlib.sha256(output).hexdigest(),
                  tag=ARROWS, bytes=len(output), tags=c.count, checksum=hex(c.u32(0x64)))
    return output, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    output, report = polish(args.source.read_bytes())
    with args.output.open('xb') as stream:
        stream.write(output)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
