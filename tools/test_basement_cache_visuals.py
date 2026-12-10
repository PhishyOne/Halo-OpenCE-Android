"""Asset-free CE cache repair checks; no retail map is needed."""
import hashlib
import struct
import zlib

import pytest

from basement_cache_visuals import BASE, Cache, repair


def fixture():
    data=bytearray(0x2800)
    def u(offset,*values):struct.pack_into('<'+'I'*len(values),data,offset,*values)
    va=0x41880000;tag=0x1800;bsp=0x818
    u(0,0x68656164,609,len(data));u(16,tag,0x1000)
    u(tag,BASE+0x28,0,0,3);u(tag+20,len(data));u(tag+32,0)
    for i,(group,meta,name) in enumerate([(0x73636e72,0x200,b'scenario'),
            (0x6269746d,0xa00,b'ui\\hud'),(0x73627370,0,b'bsp')]):
        p=tag+0x28+i*32;n=0xb00+i*32
        u(p,group);u(p+16,BASE+n,BASE+meta if meta else 0)
        data[tag+n:tag+n+len(name)+1]=name+b'\0'
    u(tag+0x200+0x5a4,1,BASE+0x900)
    u(tag+0x900,0x800,0x1000,va);u(0x800,va+0x18)
    u(bsp+0xf8,1,va+0x300);u(bsp+0x104,1,va+0x320)
    u(0x800+0x320+20,1,va+0x400)
    m=0xc00;u(m+20,0,1);u(m+0xb4,3);u(m+0xd8,168);u(m+0xe4,va+0x600)
    struct.pack_into('<3H',data,0xb00,0,1,2)
    for i,p in enumerate(((0,0,0),(1,0,0),(0,1,0))):
        struct.pack_into('<14f',data,0xe00+i*56,*p,0,0,1,1,0,0,0,1,0,0,0)
    return reseal(data)


def reseal(data):
    crc=zlib.crc32(data[0x800:0x1800]);crc=zlib.crc32(data[0x1800:0x2800],crc)
    struct.pack_into('<I',data,0x64,crc^0xffffffff)
    return bytes(data)


def run(data,tags):return repair(data,hashlib.sha256(data).hexdigest(),tags)


def test_repair_reverses_front_and_restores_authored_scale_only(tmp_path):
    source=fixture();bitmap=tmp_path/'ui/hud.bitmap';bitmap.parent.mkdir()
    raw=bytearray(72);struct.pack_into('>H',raw,70,0x90);bitmap.write_bytes(raw)
    output,report=run(source,tmp_path)
    assert struct.unpack_from('<3H',output,0xb00)==(0,2,1)
    assert struct.unpack_from('<H',output,0x2206)==(0x90,)
    assert report['flipped_triangles']==[0] and report['hud_bitmaps']==['ui\\hud']
    allowed=set(range(0xb00,0xb06))|set(range(0x2206,0x2208))|set(range(0x64,0x68))
    assert all(i in allowed for i,(a,b) in enumerate(zip(source,output)) if a!=b)
    assert Cache(output).checksum()==struct.unpack_from('<I',output,0x64)[0]
    assert run(output,tmp_path)[0]==output  # Reapplying is byte-for-byte inert.


def test_repair_preserves_correct_winding_and_rejects_wrong_source(tmp_path):
    data=bytearray(fixture());struct.pack_into('<3H',data,0xb00,0,2,1);source=reseal(data)
    assert run(source,tmp_path)[0]==source
    with pytest.raises(ValueError,match='SHA256'):repair(source,'0'*64,tmp_path)
    damaged=bytearray(source);damaged[0xe00]^=1
    with pytest.raises(ValueError,match='checksum'):run(damaged,tmp_path)


@pytest.mark.parametrize('field,value,error',[(0xb02,4,'render vertex'),
    (0xce4,0x40000000,'BSP pointer'),(0xc18,2,'vertex/surface range')])
def test_repair_rejects_bad_mesh_ranges(tmp_path,field,value,error):
    data=bytearray(fixture());struct.pack_into('<H' if field==0xb02 else '<I',data,field,value)
    with pytest.raises(ValueError,match=error):run(reseal(data),tmp_path)
