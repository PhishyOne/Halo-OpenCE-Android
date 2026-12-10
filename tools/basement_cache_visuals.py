"""Repair only render winding and authored HUD scale flags in a private CE cache.

No retail bytes belong in git. The input remains untouched; callers must pin
its SHA256. Layouts come from port/linux/game/cache_file_formats.c.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import struct
import zlib

PLAYTEST3_SHA256='a29c629adc62b54ff5327dcf2b69d4a85257fd4b9616622bb9316e47a03cda56'
BASE=0x40440000


class Cache:
    def __init__(self,data):
        self.data=bytearray(data)
        if self.u32(0)!=0x68656164 or self.u32(4)!=609 or self.u32(8)!=len(data):
            raise ValueError('Expected an uncompressed Custom Edition cache')
        self.tag,self.tag_size=self.u32(16),self.u32(20)
        self.range(self.tag,self.tag_size)
        self.instances=self.ptr(self.u32(self.tag));self.count=self.u32(self.tag+12)
        if not 0<self.count<=65536:raise ValueError('Invalid tag count')
        self.range(self.instances,self.count*32)
        self.scenario=self.tag_meta(self.u32(self.tag+4)&65535)
        n,refs=self.block(self.scenario+0x5a4,32,self.ptr)
        if n!=1:raise ValueError('Basement repair requires one BSP')
        self.bsp_start,self.bsp_size,self.bsp_address=struct.unpack_from('<III',self.data,refs)
        if self.bsp_start!=0x800:raise ValueError('Expected the single BSP at the CE payload start')
        self.range(self.bsp_start,self.bsp_size)
        self.bsp=self.bptr(self.u32(self.bsp_start))
        self.model,self.model_size=self.u32(self.tag+20),self.u32(self.tag+32)
        self.range(self.model,self.model_size)
        if self.checksum()!=self.u32(0x64):raise ValueError('Input cache checksum mismatch')

    def range(self,offset,size):
        if offset<0 or size<0 or offset+size>len(self.data):raise ValueError('Cache range outside file')
        return offset

    def u32(self,offset):
        self.range(offset,4)
        return struct.unpack_from('<I',self.data,offset)[0]

    def ptr(self,address):
        offset=address-BASE
        if not 0<=offset<self.tag_size:raise ValueError('Tag pointer outside cache')
        return self.tag+offset

    def bptr(self,address):
        offset=address-self.bsp_address
        if not 0<=offset<self.bsp_size:raise ValueError('BSP pointer outside cache')
        return self.bsp_start+offset

    def block(self,offset,stride,convert):
        count,address=self.u32(offset),self.u32(offset+4)
        if count>131072:raise ValueError('Oversized cache block')
        start=convert(address) if count else 0
        self.range(start,count*stride)
        if count:
            end=self.bsp_start+self.bsp_size if convert==self.bptr else self.tag+self.tag_size
            if start+count*stride>end:raise ValueError('Cache block spans outside its region')
        return count,start

    def tag_meta(self,index):
        if not 0<=index<self.count:raise ValueError('Invalid tag handle')
        return self.ptr(self.u32(self.instances+index*32+20))

    def tags(self):
        for i in range(self.count):
            p=self.instances+i*32;name=self.ptr(self.u32(p+16))
            end=self.data.find(b'\0',name,min(name+512,self.tag+self.tag_size))
            if end<0:raise ValueError('Unterminated tag path')
            yield self.data[name:end].decode('ascii'),self.u32(p),self.tag_meta(i) if self.u32(p+20) else None

    def checksum(self):
        # CE checks BSP bytes in file order, model data, then tag data.
        crc=zlib.crc32(self.data[0x800:0x800+self.bsp_size])
        crc=zlib.crc32(self.data[self.model:self.model+self.model_size],crc)
        return zlib.crc32(self.data[self.tag:self.tag+self.tag_size],crc)^0xffffffff


def repair(data,source_sha256,tags):
    if hashlib.sha256(data).hexdigest()!=source_sha256:raise ValueError('Source SHA256 differs')
    cache=Cache(data);allowed=set();flipped=[];hud=[]
    count,surfaces=cache.block(cache.bsp+0xf8,6,cache.bptr)
    lm_count,lightmaps=cache.block(cache.bsp+0x104,32,cache.bptr)
    covered=set()
    for li in range(lm_count):
        mat_count,materials=cache.block(lightmaps+li*32+20,256,cache.bptr)
        for mi in range(mat_count):
            material=materials+mi*256
            first,n=cache.u32(material+20),cache.u32(material+24)
            vertex_count=cache.u32(material+0xb4)
            size=cache.u32(material+0xd8);vertices=cache.bptr(cache.u32(material+0xe4))
            if vertex_count>65535 or size<vertex_count*56 or first+n>count:
                raise ValueError('Invalid material vertex/surface range')
            cache.range(vertices,size)
            if vertices+size>cache.bsp_start+cache.bsp_size:
                raise ValueError('Material vertices span outside BSP')
            for sid in range(first,first+n):
                if sid in covered:raise ValueError('Overlapping material surface ranges')
                covered.add(sid);off=surfaces+sid*6
                ids=struct.unpack_from('<3H',cache.data,off)
                if any(i>=vertex_count for i in ids):raise ValueError('Invalid render vertex')
                v=[struct.unpack_from('<14f',cache.data,vertices+i*56) for i in ids]
                if not all(math.isfinite(x) for p in v for x in p):raise ValueError('Non-finite render vertex')
                a=[v[1][i]-v[0][i] for i in range(3)];b=[v[2][i]-v[0][i] for i in range(3)]
                normal=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
                length=math.sqrt(sum(x*x for x in normal))
                facing=sum(normal[i]*sum(p[3+i] for p in v)/3 for i in range(3))/length if length>1e-10 else 0
                if facing>.9:
                    struct.pack_into('<3H',cache.data,off,ids[0],ids[2],ids[1])
                    allowed.update(range(off,off+6));flipped.append(sid)
    if len(covered)!=count:raise ValueError('Unowned render surfaces')
    for name,group,meta in cache.tags():
        if group!=0x6269746d:continue
        path=PureWindowsPath(name)
        if path.is_absolute() or '..' in path.parts:raise ValueError('Unsafe bitmap tag path')
        source=tags.joinpath(*path.parts).with_suffix('.bitmap')
        if not source.is_file():continue
        raw=source.read_bytes()
        if len(raw)<72:raise ValueError('Truncated source bitmap')
        mask=struct.unpack_from('>H',raw,70)[0]&0x90
        old=struct.unpack_from('<H',cache.data,meta+6)[0]
        if mask and old|mask!=old:
            struct.pack_into('<H',cache.data,meta+6,old|mask)
            allowed.update(range(meta+6,meta+8));hud.append(name)
    struct.pack_into('<I',cache.data,0x64,cache.checksum());allowed.update(range(0x64,0x68))
    changed=[i for i,(a,b) in enumerate(zip(data,cache.data)) if a!=b]
    if any(i not in allowed for i in changed):raise ValueError('Change outside visual fields')
    Cache(cache.data)  # Independently recheck the final checksum and ranges.
    return bytes(cache.data),dict(source_sha256=source_sha256,sha256=hashlib.sha256(cache.data).hexdigest(),
        bytes=len(data),render_triangles=count,flipped_triangles=flipped,hud_bitmaps=hud,
        changed_bytes=len(changed),only_render_indices_hud_flags_and_checksum_changed=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--tags',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
    p.add_argument('--source-sha256',default=PLAYTEST3_SHA256)
    a=p.parse_args()
    if a.source.resolve()==a.output.resolve():p.error('Use a fresh output path; never overwrite the source')
    output,report=repair(a.source.read_bytes(),a.source_sha256,a.tags)
    with a.output.open('xb') as f:f.write(output)
    a.report.write_text(json.dumps(report,indent=2)+'\n')
    print('Reversed fronts corrected:',len(report['flipped_triangles']),'HUD bitmaps restored:',len(report['hud_bitmaps']))
