"""Normalize the private Playtest 4 cache for the unchanged v115 runtime.

Only pinned visual metadata and existing texture allocations are edited.
Original render geometry, collision, paths and scenario data remain intact.
No game assets belong in this repository.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from basement_cache_visuals import Cache
from hud_assets import decode_dxt

PLAYTEST4_SHA256 = 'e315b05fa6b8add5db0c1f0487e0812fad183a1c846e09afd8dbc2bff239d776'


def polish(data, source_sha256=PLAYTEST4_SHA256):
    if hashlib.sha256(data).hexdigest() != source_sha256:
        raise ValueError('Source SHA256 differs')
    cache = Cache(data)
    tags = list(cache.tags())
    names = {name: (group, meta) for name, group, meta in tags}
    allowed = []
    report = {'source_sha256': source_sha256, 'runtime': 'unchanged v115',
              'placements': [], 'resized_bitmaps': [], 'wall_shaders': []}

    def write(offset, raw):
        cache.range(offset, len(raw))
        cache.data[offset:offset + len(raw)] = raw
        allowed.append((offset, offset + len(raw)))

    def flagged(reference):
        handle = cache.u32(reference + 12)
        if handle == 0xffffffff:
            return False
        index = handle & 65535
        if index >= len(tags):
            raise ValueError('Invalid HUD bitmap reference')
        _, group, meta = tags[index]
        return group == 0x6269746d and struct.unpack_from('<H', cache.data, meta + 6)[0] & 0x90 == 0x90

    def placement(name, offset, reference):
        if not flagged(reference):
            return
        scales = struct.unpack_from('<2f', cache.data, offset + 4)
        if not all(0 < value <= 32 for value in scales):
            raise ValueError('Invalid HUD placement scale')
        # v115 already halves these placements once. The restored tagset's
        # independent bitmap/forced-highres scales require another half.
        write(offset + 4, struct.pack('<2f', *(value * .5 for value in scales)))
        report['placements'].append({'tag': name, 'offset': offset, 'before': scales})

    def block_placements(name, block, stride, offset):
        count, start = cache.block(block, stride, cache.ptr)
        for i in range(count):
            point = start + i * stride + offset
            placement(name, point, point + 36)

    def items(name, block, stride, reference):
        count, start = cache.block(block, stride, cache.ptr)
        for i in range(count):
            placement(name, start + i * stride, reference)

    for name, group, meta in tags:
        if group == 0x756e6869:  # unit_hud_interface
            for offset in (0x24, 0x8c, 0xf4, 0x17c, 0x1e4, 0x26c, 0x2d4):
                placement(name, meta + offset, meta + offset + 36)
            block_placements(name, meta + 0x3a4, 0x84, 0)
            for offset in (0x14, 0x7c):
                block_placements(name, meta + 0x3cc, 0x144, offset)
        elif group == 0x77706869:  # weapon_hud_interface
            for offset in (0x60, 0x6c):
                block_placements(name, meta + offset, 0xb4, 0x24)
            for offset, stride in ((0x84, 0x6c), (0x90, 0x88)):
                count, start = cache.block(meta + offset, 0x68, cache.ptr)
                for i in range(count):
                    element = start + i * 0x68
                    items(name, element + 0x34, stride, element + 0x24)
        elif group == 0x67726869:  # grenade_hud_interface
            for offset in (0x24, 0x8c):
                placement(name, meta + offset, meta + offset + 36)
            items(name, meta + 0x15c, 0x88, meta + 0x14c)

    def bitmap_records(name):
        group, meta = names[name]
        if group != 0x6269746d:
            raise ValueError('Expected bitmap')
        count, start = cache.block(meta + 96, 48, cache.ptr)
        return [start + i * 48 for i in range(count)]

    # Prompt icons bypass placement conversion; digits have their own scale
    # path. Reduce their physical raster size while keeping the original raw
    # allocations and normalized sprite rectangles. No image moves in file.
    for name, factor in ((r'ui\hud\bitmaps\combined\hud_msg_icons', 4),
                         (r'ui\hud\bitmaps\combined\hud_counter_numbers', 2)):
        for record in bitmap_records(name):
            width, height, depth, kind, fmt, flags = struct.unpack_from('<6H', cache.data, record + 4)
            mips = struct.unpack_from('<H', cache.data, record + 20)[0]
            raw, size = cache.u32(record + 24), cache.u32(record + 28)
            cache.range(raw, size)
            if depth != 1 or kind != 0 or fmt != 3 or mips or width % factor or height % factor or size != width * height * 2:
                raise ValueError('Unexpected HUD bitmap layout')
            pixels = np.frombuffer(cache.data, np.uint8, width * height * 2, raw).reshape(height, width, 2)
            channels = [Image.fromarray(pixels[..., i]).resize((width // factor, height // factor), Image.Resampling.BOX)
                        for i in range(2)]
            resized = np.stack([np.asarray(channel) for channel in channels], axis=-1).tobytes()
            write(raw, resized)
            write(record + 4, struct.pack('<2H', width // factor, height // factor))
            registration = struct.unpack_from('<2h', cache.data, record + 16)
            write(record + 16, struct.pack('<2h', *(round(value / factor) for value in registration)))
            write(record + 28, struct.pack('<I', len(resized)))
            report['resized_bitmaps'].append({'tag': name, 'factor': factor, 'record': record})

    def read_image(name, ladder_image=True):
        records = bitmap_records(name)
        if len(records) != 1:
            raise ValueError('Expected one environment image')
        record = records[0]
        width, height, depth, kind, fmt, flags = struct.unpack_from('<6H', cache.data, record + 4)
        if depth != 1 or kind != 0 or fmt not in (10, 11, 14, 15, 16) or (ladder_image and (width, height) != (256, 256)):
            raise ValueError('Unexpected environment bitmap layout')
        raw, size = cache.u32(record + 24), cache.u32(record + 28)
        cache.range(raw, size)
        if fmt in (14, 15, 16):
            pixels = decode_dxt({14: 'dxt1', 15: 'dxt3', 16: 'dxt5'}[fmt], cache.data[raw:raw + size], width, height)
        else:
            pixels = np.frombuffer(cache.data, np.uint8, width * height * 4, raw).reshape(height, width, 4)[..., [2, 1, 0, 3]].copy()
        return record, pixels

    ladder = r'levels\test\beavercreek\bitmaps\beaver ladder'
    wall = r'levels\b30\bitmaps\metal plate floor'
    lr, lp = read_image(ladder)
    br, bp = read_image(ladder + ' bump')
    _, wp = read_image(wall)
    _, wb = read_image(wall + ' bump')
    wp[..., :3] = np.clip(wp[..., :3].astype(np.float32) * 1.8 + 20, 0, 255).astype(np.uint8)
    # The ladder shader takes its cutout from the bump map's alpha, not the
    # diffuse/specular alpha. Back those holes with the existing metal plate.
    mask = (bp[..., 3:4] >= 128).astype(np.float32)
    diffuse = np.rint(lp * mask + wp * (1 - mask)).astype(np.uint8)
    bump = np.rint(bp * mask + wb * (1 - mask)).astype(np.uint8)
    bump[..., 3] = 255

    def replace_environment(record, pixels, compressed):
        raw, capacity = cache.u32(record + 24), cache.u32(record + 28)
        mips = struct.unpack_from('<H', cache.data, record + 20)[0]
        payload = bytearray()
        image = Image.fromarray(pixels)
        width, height = image.size
        fmt = struct.unpack_from('<H', cache.data, record + 12)[0]
        encoding = {14: 'DXT1', 15: 'DXT3', 16: 'DXT5'}.get(fmt)
        for level in range(mips + 1):
            if level:
                image = image.resize((max(1, width >> level), max(1, height >> level)), Image.Resampling.BOX)
            if compressed:
                out = io.BytesIO()
                image.save(out, format='DDS', pixel_format=encoding)
                dds = out.getvalue()
                if dds[84:88] != encoding.encode():
                    raise ValueError('DDS encoder produced the wrong format')
                payload.extend(dds[128:])
            else:
                payload.extend(np.asarray(image)[..., [2, 1, 0, 3]].tobytes())
        if len(payload) != capacity:
            raise ValueError('Replacement mip allocation differs')
        write(raw, payload)

    replace_environment(lr, diffuse, True)
    replace_environment(br, bump, False)
    report['ladder_backing'] = {'opaque_bump_alpha': True, 'geometry_changed': False,
                               'background': wall, 'diffuse_record': lr, 'bump_record': br}

    # This prototype has no baked lightmaps. v115's directional fallback
    # makes vertical walls nearly black. Bias only underground wall shading
    # normals toward the room's upward fill, re-orthogonalizing tangents.
    # Positions, UVs, render indices and physical collision normals are kept.
    # This is a map-local preview shading treatment, not baked lighting.
    report['wall_render_vertices'] = 0
    count, lightmaps = cache.block(cache.bsp + 0x104, 32, cache.bptr)
    for li in range(count):
        materials_count, materials = cache.block(lightmaps + li * 32 + 20, 256, cache.bptr)
        for mi in range(materials_count):
            material = materials + mi * 256
            count = cache.u32(material + 0xb4)
            size = cache.u32(material + 0xd8)
            vertices = cache.bptr(cache.u32(material + 0xe4))
            if size < count * 56:
                raise ValueError('Truncated render vertices')
            cache.range(vertices, count * 56)
            affected = 0
            for i in range(count):
                offset = vertices + i * 56
                vertex = np.array(struct.unpack_from('<14f', cache.data, offset))
                normal = vertex[3:6]
                if vertex[2] >= -1.0 or abs(normal[2]) >= .3:
                    continue
                normal = normal + [0., 0., .85]
                normal /= np.linalg.norm(normal)
                tangent = vertex[9:12] - normal * np.dot(vertex[9:12], normal)
                if np.linalg.norm(tangent) < 1e-6:
                    tangent = np.cross(np.eye(3)[np.argmin(abs(normal))], normal)
                tangent /= np.linalg.norm(tangent)
                binormal = np.cross(normal, tangent)
                write(offset + 12, struct.pack('<9f', *normal, *binormal, *tangent))
                affected += 1
            if affected:
                handle = cache.u32(material + 12) & 65535
                report['wall_shaders'].append(tags[handle][0])
                report['wall_render_vertices'] += affected

    write(0x64, struct.pack('<I', cache.checksum()))
    Cache(cache.data)
    changed = np.flatnonzero(np.frombuffer(data, np.uint8) != np.frombuffer(cache.data, np.uint8))
    mask = np.zeros(len(data), dtype=bool)
    for start, end in allowed:
        mask[start:end] = True
    if not mask[changed].all():
        raise ValueError('Unexpected nonvisual change')
    report.update(sha256=hashlib.sha256(cache.data).hexdigest(), bytes=len(data),
                  changed_bytes=len(changed), positions_collision_paths_and_scenario_unchanged=True)
    return bytes(cache.data), report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    result, report = polish(args.source.read_bytes())
    with args.output.open('xb') as stream:
        stream.write(result)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print('HUD placements:', len(report['placements']), 'wall materials:', len(report['wall_shaders']))
