"""Synthetic HUD identity tests. No game data is required."""
import struct
import pytest
from basement_cache_damage import ARROWS, arrow_meta, polish
from basement_cache_visuals import BASE, Cache


def fixture():
    c = Cache.__new__(Cache)
    c.data = bytearray(0x3000)
    c.tag, c.tag_size, c.instances, c.count = 0x1000, 0x2000, 0x1028, 2
    for i, (name, group, meta) in enumerate(((r'ui\hud\default', 0x68756467, 0x400),
                                             (ARROWS, 0x6269746d, 0xa00))):
        offset = 0x100 + 0x80 * i
        struct.pack_into('<8I', c.data, c.instances + 32 * i, group, 0, 0, 0xedf00000 + i,
                         BASE + offset, BASE + meta, 0, 0)
        c.data[c.tag + offset:c.tag + offset + len(name)] = name.encode()
    struct.pack_into('<I', c.data, 0x1744, 0xedf00001)
    struct.pack_into('<2I', c.data, 0x1a54, 2, BASE + 0xb00)
    return c


def test_damage_reference():
    assert arrow_meta(fixture()) == 0x1a00


@pytest.mark.parametrize('offset,value', [(0x1744, 0xe0000001), (0x1744, 0xedf00002),
                                          (0x1048, 0), (0x1180, 0), (0x1a54, 1)])
def test_stale_or_wrong_reference(offset, value):
    c = fixture()
    struct.pack_into('<I', c.data, offset, value)
    with pytest.raises(ValueError):
        arrow_meta(c)


def test_wrong_input():
    with pytest.raises(ValueError, match='Playtest 6'):
        polish(b'unrelated map')
