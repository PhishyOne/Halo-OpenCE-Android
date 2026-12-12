"""Normalize Playtest 5's direct HUD art and center its sniper scope panel.

Appends one visual-only HUD child and a relocated tag index. All existing tag
handles/pointers remain valid. Geometry, collision and game rules are untouched.
Retail cache bytes must remain outside the source repository.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from basement_cache_visuals import BASE, Cache

SOURCE_SHA256 = 'af148409e61f813ba130afa74ab73c09496a241c0962f4906bebae2a33c23cbc'
MASKS = (r'ui\hud\bitmaps\combined\hud_waypoints',
         r'ui\hud\bitmaps\pistol\pistol_scope_mask',
         r'ui\hud\bitmaps\pistol\pistol_scope_mask split',
         r'ui\hud\bitmaps\sniper\sniper_scope_mask2',
         r'ui\hud\bitmaps\sniper\sniper_scope_mask_sm')


def resize(cache, meta, write, factor=4):
    count, start = cache.block(meta + 96, 48, cache.ptr)
    if count != 1:
        raise ValueError('Expected one direct HUD image')
    record = start
    width, height, depth, kind, fmt, flags = struct.unpack_from('<6H', cache.data, record + 4)
    mips = struct.unpack_from('<H', cache.data, record + 20)[0]
    raw, size = cache.u32(record + 24), cache.u32(record + 28)
    cache.range(raw, size)
    if (depth, kind, fmt, mips, size) != (1, 0, 3, 0, width * height * 2) or width % factor or height % factor:
        raise ValueError('Unexpected direct HUD bitmap layout')
    pixels = np.frombuffer(cache.data, np.uint8, width * height * 2, raw).reshape(height, width, 2)
    channels = [np.asarray(Image.fromarray(pixels[..., i]).resize(
        (width // factor, height // factor), Image.Resampling.BOX)) for i in range(2)]
    payload = np.stack(channels, axis=-1).tobytes()
    registration = struct.unpack_from('<2h', cache.data, record + 16)
    write(raw, payload)
    write(record + 4, struct.pack('<2H', width // factor, height // factor))
    write(record + 16, struct.pack('<2h', *(round(value / factor) for value in registration)))
    write(record + 28, struct.pack('<I', len(payload)))
    return {'before': [width, height], 'after': [width // factor, height // factor],
            'record': record, 'raw_allocation_preserved': True}


def center_scope(cache, meta, write):
    # A separate center-anchored child keeps the ammunition panel on its
    # original corner. Pixel offsets cannot do this across screen widths.
    if struct.unpack_from('<H', cache.data, meta + 60)[0] != 0:
        raise ValueError('Expected corner-anchored sniper HUD')
    count, statics = cache.block(meta + 96, 180, cache.ptr)
    numbers_count, numbers = cache.block(meta + 120, 160, cache.ptr)
    if count != 3 or numbers_count != 2:
        raise ValueError('Unexpected sniper HUD panel')
    if [struct.unpack_from('<2h', cache.data, statics + i * 180 + 36) for i in (1, 2)] != [(-176, 9), (176, 9)]:
        raise ValueError('Unexpected sniper side offsets')
    if cache.tag + cache.tag_size != len(cache.data) or cache.count >= 65535:
        raise ValueError('Expected final tag region with index capacity')
    child = bytearray(380)
    child[:60] = cache.data[meta:meta + 60]  # Original parent and flash cutoffs.
    struct.pack_into('<H', child, 60, 4)  # center
    struct.pack_into('<3I', child, 96, 2, BASE + statics + 180 - cache.tag, 0)
    child[120:132] = cache.data[meta + 120:meta + 132]
    name = b'ui\\hud\\basement sniper scope\0'
    def append(raw):
        cache.data.extend(b'\0' * ((-len(cache.data)) % 4))
        offset = len(cache.data)
        cache.data.extend(raw)
        return BASE + offset - cache.tag
    name_pointer = append(name)
    meta_pointer = append(child)
    instances = bytearray(cache.data[cache.instances:cache.instances + cache.count * 32])
    last_id = struct.unpack_from('<I', instances, (cache.count - 1) * 32 + 12)[0]
    handle = (((last_id >> 16) + 1) % 65535 << 16) | cache.count
    instances.extend(struct.pack('<8I', 0x77706869, 0xffffffff, 0xffffffff,
                                 handle, name_pointer, meta_pointer, 0, 0))
    index_pointer = append(instances)
    write(meta, struct.pack('<4I', 0x77706869, name_pointer, len(name) - 1, handle))
    write(meta + 96, struct.pack('<I', 1))  # Keep only original ammunition static.
    write(meta + 120, struct.pack('<I', 0))  # Scope numbers are in the centered child.
    write(cache.tag, struct.pack('<I', index_pointer))
    write(cache.tag + 12, struct.pack('<I', cache.count + 1))
    write(8, struct.pack('<I', len(cache.data)))
    write(20, struct.pack('<I', len(cache.data) - cache.tag))
    return {'child_index': cache.count, 'child_handle': handle, 'anchor': 'center',
            'scope_statics': 2, 'scope_numbers': 2, 'ammunition_anchor_preserved': True}


def polish(source, expected_sha256=SOURCE_SHA256):
    if hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError('Source SHA256 differs')
    cache = Cache(source)
    tags = list(cache.tags())
    by_key = {(name, group): meta for name, group, meta in tags}
    allowed = []
    def write(offset, raw):
        cache.range(offset, len(raw))
        cache.data[offset:offset + len(raw)] = raw
        allowed.append((offset, offset + len(raw)))
    report = {'source_sha256': expected_sha256, 'resized': [], 'runtime': 'v115 or newer'}
    for name in MASKS:
        meta = by_key[(name, 0x6269746d)]
        report['resized'].append(dict(tag=name, **resize(cache, meta, write)))
    report['scope_panel'] = center_scope(cache, by_key[(r'weapons\sniper rifle\sniper rifle', 0x77706869)], write)
    struct.pack_into('<I', cache.data, 0x64, 0)
    # Reparse only after sealing: appended tag index and child are in tag data.
    cache.tag_size = len(cache.data) - cache.tag
    write(0x64, struct.pack('<I', cache.checksum()))
    final = Cache(cache.data)
    if len(list(final.tags())) != cache.count + 1:
        raise ValueError('New HUD tag missing from relocated index')
    mask = np.zeros(len(source), dtype=bool)
    for start, end in allowed:
        mask[start:min(end, len(source))] = True
    changed = np.flatnonzero(np.frombuffer(source, np.uint8) != np.frombuffer(cache.data, np.uint8, len(source)))
    if not mask[changed].all():
        raise ValueError('Unexpected nonvisual mutation')
    if source[cache.bsp_start:cache.bsp_start + cache.bsp_size] != cache.data[cache.bsp_start:cache.bsp_start + cache.bsp_size]:
        raise ValueError('BSP changed')
    report.update(sha256=hashlib.sha256(cache.data).hexdigest(), bytes=len(cache.data),
                  changed_existing_bytes=len(changed), appended_visual_bytes=len(cache.data) - len(source),
                  geometry_collision_scenario_and_existing_handles_preserved=True)
    return bytes(cache.data), report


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
