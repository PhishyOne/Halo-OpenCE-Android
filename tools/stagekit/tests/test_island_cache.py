"""Read back the compiled CE cache, including collision and render references."""
from collections import defaultdict
from itertools import product
import struct
import sys
from pathlib import Path

import runner


def test_compiled_island_preserves_solids_and_visibility(stagekit, tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import orchard
    from island_visibility import partition
    scene = orchard.build()
    data = runner.generate(stagekit, 'royale_crossroads', tmp_path).read_bytes()
    u32 = lambda p: struct.unpack_from('<I', data, p)[0]
    tag_offset = u32(0x10)
    tag_base = u32(tag_offset) - 0x28

    def tag_address(handle):
        return tag_offset + u32(tag_offset + 0x28 + (handle & 65535)*32 + 20) - tag_base

    def block(offset, base=tag_base, file_offset=tag_offset):
        count, ptr = struct.unpack_from('<iI', data, offset)
        return count, file_offset + ptr - base

    # Standard CE scenario, object, collision node and BSP layouts.
    scenario = tag_address(u32(tag_offset+4))
    count, placements = block(scenario+0x210)
    palette_count, palette = block(scenario+0x21c)
    assert count == palette_count <= 100
    actual = []
    for i in range(count):
        entry = placements + i*0x48
        index = struct.unpack_from('<H', data, entry)[0]
        origin = struct.unpack_from('<3f', data, entry+8)
        assert abs(origin[2]*3.048-250) < .001
        obj = tag_address(u32(palette+index*0x30+12))
        collision = tag_address(u32(obj+0x7c))
        nodes, address = block(collision+0x28c)
        assert 1 <= nodes <= 48
        for j in range(nodes):
            bsps, bsp = block(address+j*0x40+0x34)
            assert bsps == 1
            corners, vertices = block(bsp+0x54)
            assert corners == 8
            points = [struct.unpack_from('<3f', data, vertices+k*16) for k in range(8)]
            low = [(min(p[k] for p in points)+origin[k])*3.048 for k in range(3)]
            high = [(max(p[k] for p in points)+origin[k])*3.048 for k in range(3)]
            actual.append((*low, *(high[k]-low[k] for k in range(3))))
    # Millimetre precision compares every authored wall, floor and tree trunk,
    # including duplicate shapes in different places and all grouped nodes.
    buckets = defaultdict(list)
    for box in scene.solids:
        buckets[tuple(round(v) for v in box[:3])].append(box)
    for box in actual:
        cell = tuple(round(v) for v in box[:3])
        match = None
        for delta in product((-1, 0, 1), repeat=3):
            candidates = buckets[tuple(a+b for a, b in zip(cell, delta))]
            match = next((b for b in candidates if max(abs(a-b) for a, b in zip(box, b)) < .001), None)
            if match is not None:
                candidates.remove(match)
                break
        assert match is not None, box
    assert not any(buckets.values()), 'An authored collision part was omitted'

    bsp = 0x818
    bsp_base = u32(0x800)-0x18
    clusters, address = block(bsp+0x134, bsp_base, 0x800)
    expected, _, _, groups = partition(scene.faces)
    assert clusters == len(expected) == 64
    for i, (_, _, first, size) in enumerate(expected):
        count, refs = block(address+i*0x68+0x44, bsp_base, 0x800)
        assert count == size <= 32768
        assert list(struct.unpack_from('<'+str(count)+'I', data, refs)) == groups[first:first+size]
