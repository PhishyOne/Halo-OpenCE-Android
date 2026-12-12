"""Asset-free checks for direct HUD sampling and independent scope anchoring."""
import struct
import numpy as np
import pytest
from basement_cache_visuals import BASE, Cache
from basement_cache_scopes import resize, center_scope, polish


def cache_fixture():
    c=Cache.__new__(Cache)
    c.data=bytearray(0x3000);c.tag=0x1000;c.tag_size=0x2000;c.count=2;c.instances=0x1028
    struct.pack_into('<4I',c.data,c.tag,BASE+0x28,0,0,2)
    for i in range(2):struct.pack_into('<8I',c.data,c.instances+32*i,0x77706869,0xffffffff,0xffffffff,0xe0000000+i,BASE+0x100,BASE+0x400,0,0)
    def write(offset,raw):
        c.range(offset,len(raw));c.data[offset:offset+len(raw)]=raw
    return c,write


def test_scope_child_preserves_ammunition_and_existing_handles():
    c,w=cache_fixture();m=0x1400;s=0x1600;n=0x1900
    parent=struct.pack('<4I',0x77706869,BASE+0x300,7,0xe0000000)
    c.data[m:m+16]=parent
    struct.pack_into('<3I',c.data,m+96,3,BASE+s-c.tag,0)
    struct.pack_into('<3I',c.data,m+120,2,BASE+n-c.tag,0)
    for i,x in ((1,-176),(2,176)):struct.pack_into('<2h',c.data,s+i*180+36,x,9)
    old_index=bytes(c.data[c.instances:c.instances+64]);old_elements=bytes(c.data[s:s+540]);old_numbers=bytes(c.data[n:n+320])
    r=center_scope(c,m,w)
    c.tag_size=c.u32(20)
    assert r['child_index']==2 and r['ammunition_anchor_preserved']
    new_table=c.ptr(c.u32(c.tag));new_instance=new_table+64
    assert c.data[new_table:new_table+64]==old_index
    assert c.u32(c.tag+12)==3 and c.u32(8)==len(c.data) and c.u32(20)==len(c.data)-c.tag
    child=c.ptr(c.u32(new_instance+20))
    assert c.data[child:child+16]==parent
    assert struct.unpack_from('<H',c.data,child+60)[0]==4
    assert c.u32(child+96)==2 and c.ptr(c.u32(child+100))==s+180
    assert c.data[child+120:child+132]==struct.pack('<3I',2,BASE+n-c.tag,0)
    assert c.u32(m+12)==c.u32(new_instance+12)==r['child_handle']
    assert c.u32(m+96)==1 and c.u32(m+120)==0
    assert struct.unpack_from('<H',c.data,m+60)[0]==0
    assert c.data[s:s+540]==old_elements and c.data[n:n+320]==old_numbers
    for off in (108,132,144,172):assert c.u32(child+off)==0


@pytest.mark.parametrize('bad',('anchor','count','offset','region'))
def test_scope_unexpected_layout_fails_before_append(bad):
    c,w=cache_fixture();m=0x1400;s=0x1600
    struct.pack_into('<3I',c.data,m+96,3,BASE+s-c.tag,0)
    struct.pack_into('<3I',c.data,m+120,2,BASE+0x900,0)
    for i,x in ((1,-176),(2,176)):struct.pack_into('<2h',c.data,s+i*180+36,x,9)
    if bad=='anchor':struct.pack_into('<H',c.data,m+60,4)
    if bad=='count':struct.pack_into('<I',c.data,m+96,2)
    if bad=='offset':struct.pack_into('<h',c.data,s+180+36,-100)
    if bad=='region':c.tag_size-=4
    before=bytes(c.data)
    with pytest.raises(ValueError):center_scope(c,m,w)
    assert c.data==before


def image_fixture():
    c,w=cache_fixture();meta=0x1400;q=0x1500;raw=0x1800
    struct.pack_into('<3I',c.data,meta+96,1,BASE+q-c.tag,0)
    struct.pack_into('<6H',c.data,q+4,8,8,1,0,3,0x90)
    struct.pack_into('<2h',c.data,q+16,4,4)
    struct.pack_into('<2I',c.data,q+24,raw,128)
    pixels=np.stack((np.arange(64,dtype=np.uint8).reshape(8,8),np.full((8,8),200,np.uint8)),axis=-1)
    c.data[raw:raw+128]=pixels.tobytes()
    return c,w,meta,q,raw


def test_resize_both_channels_registration_and_capacity():
    c,w,m,q,p=image_fixture();tail=bytes(c.data[p+8:p+128]);r=resize(c,m,w)
    assert r['after']==[2,2] and c.u32(q+28)==8
    assert struct.unpack_from('<2H',c.data,q+4)==(2,2)
    assert struct.unpack_from('<2h',c.data,q+16)==(1,1)
    out=np.frombuffer(c.data,np.uint8,8,p).reshape(2,2,2)
    assert np.array_equal(out[:,:,1],np.full((2,2),200))
    assert np.allclose(out[:,:,0],[[13.5,17.5],[45.5,49.5]],atol=1)
    assert c.data[p+8:p+128]==tail
    assert struct.unpack_from('<H',c.data,q+14)[0]==0x90


@pytest.mark.parametrize('offset,fmt,value',[(12,'H',14),(20,'H',1),(4,'H',7),(28,'I',127)])
def test_resize_rejects_incompatible_image(offset,fmt,value):
    c,w,m,q,p=image_fixture();struct.pack_into('<'+fmt,c.data,q+offset,value);before=bytes(c.data)
    with pytest.raises(ValueError):resize(c,m,w)
    assert c.data==before


def test_wrong_source_rejected():
    with pytest.raises(ValueError,match='SHA256'):polish(b'not the private Playtest 5 map')
