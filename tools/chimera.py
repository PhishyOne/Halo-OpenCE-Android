"""Build a separate Chimera cache from the owner's Playtest 7. No source assets are included."""
import argparse
import hashlib
import json
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from basement_cache_visuals import Cache
from map_splice import (Box, Polygon, polygon_normal, split_polygon, subtract_boxes,
                        triangulate, unit, split_t_junctions, limit_collision_edges)
from splice_bsp import AirTree, collision_arrays, signed, leaf, LEAF, MASK

SOURCE = '3f39bd98705561ee9b004128cfefe7f2029f2b05c3eab8ab2b2ee17bf450580a'
FORMATS = ['3i','4f','HHi','2i','3f2i','iiBbh','6i','3fi']


def rows(c, p, fmt):
    n, start = c.block(p, struct.calcsize('<'+fmt), c.bptr)
    return [list(row) for row in struct.iter_unpack('<'+fmt, c.data[start:start + n*struct.calcsize('<'+fmt)])]


def extract(c):
    base = c.bptr(c.u32(c.bsp+0xb4))
    nodes,planes,leaves,_,_,surfaces,edges,vertices = [rows(c,base+12*i,fmt) for i,fmt in enumerate(FORMATS)]
    tree = AirTree.__new__(AirTree)
    tree.planes = list(np.array(planes))
    tree.nodes = nodes
    tree.leaf_count = len(leaves)
    tree.carved_plane_ids = set()
    tree.check()
    polys = []
    for sid,(plane,first,flags,_,material) in enumerate(surfaces):
        points = []
        eid = first
        for _ in range(8):
            a,b,f,r,left,right = edges[eid]
            if sid not in (left,right):
                raise ValueError('Bad surface ring')
            v,eid = (a,f) if left==sid else (b,r)
            points.append(vertices[v][:3])
            if eid==first:
                break
        if eid!=first:
            raise ValueError('Unclosed surface')
        polys.append(Polygon(points,material,flags,plane))
    return tree,polys

# Local X follows the existing access ramps. Y points out through the canyon wall.
HIGH, LOW, ROOF = -4.29772, -6.95361, -1.26
MID = (LOW+HIGH)/2
X = [128,130.2,131.8,133,135.5,137,139.5,141,143,144.5,146.35,147.65,149,150]
Y = [0,1.35,2.5,3.5,5,6,7.25,8.25,9]
UP = np.array([0.,0.,1.])


def axes(tree):
    x = unit([*tree.planes[5117][:2],0.])
    return np.array([x,np.cross(UP,x),UP])


class Passage:
    """A vertical-ended bore. Shear its floor and ceiling for a walk-out incline."""
    def __init__(self, A, x0, x1, y0, y1, floor, height, slope=0.):
        self.skip = 2 if slope else 3
        self.box = Box('passage',[(x0+x1)/2,(y0+y1)/2,floor+height/2],
                       np.eye(3),[(x1-x0)/2,(y1-y0)/2,height/2])
        self.faces = []
        self.planes = []
        for p in self.box.polygons(11):
            p.vertices[:,2] += (p.vertices[:,1]-y0)*slope
            p.vertices = p.vertices@A
            n = -polygon_normal(p.vertices)
            self.planes.append(np.r_[n,n@p.vertices[0]])
            self.faces.append(p)

    def polygons(self, material):
        yield from self.faces


def solid_parts(tree, poly):
    stack = [(0,poly)]
    while stack:
        i,face = stack.pop()
        if i == -1:
            yield face
        if i < 0:
            continue
        plane,b,f = tree.nodes[i]
        for child,p in zip((b,f),split_polygon(face,tree.planes[plane])):
            if p is not None:
                stack.append((child,p))


def cell_floor(x,y):
    # Two ramps to the high gallery, with a landing midway along the first.
    if x<133 or y>=7.25:
        return HIGH,0,0
    if y<2.5:
        if x<135.5:
            return HIGH, (MID-HIGH)/2.5, 0
        if x<137:
            return MID,0,0
        if x<139.5:
            return MID,(LOW-MID)/2.5,0
    if 143<=x<144.5 and y>=2.5:
        dy=(HIGH-LOW)/4.75
        return LOW+(y-2.5)*dy,0,dy
    if x in (135.5,146.35) and y==5:
        return MID,0,0
    if x==141 and y==3.5:
        return LOW+.48,0,0
    # Pillars, cells and sight breaks.
    if (x,y) in {(128,2.5),(128,6),(133,3.5),(149,1.35),(149,5),(137,8.25),(144.5,8.25)}:
        return ROOF,0,0
    return LOW,0,0


def gallery(tree,A):
    # The old indoor BSP is wholly behind local Y=0. Reserve the unused
    # solid half-space below the canyon for a separate monotone floor tree.
    gates={(130.2,0,-1):1.07,(146.35,0,-1):1.65,(130.2,9,1):1.65}
    return district(tree,A,X,Y,ROOF,cell_floor,gates,1)


def district(tree,A,X,Y,ROOF,cell_floor,gates,branch):
    """Replace an unused half-space on one side of the root plane."""
    faces = []
    planes = {}
    def plane(n,d):
        norm = np.linalg.norm(n)
        v = np.r_[n@A/norm,d/norm]
        key = tuple(np.round(v,7))
        if key not in planes:
            planes[key]=len(tree.planes)
            tree.planes.append(v)
        return planes[key]

    def node(p,b,f):
        tree.nodes.append([p,b,f])
        return len(tree.nodes)-1

    def face(points,normal,p,material=11):
        points = np.array(points,dtype=float)
        keep = [a for a,b in zip(points,np.roll(points,1,axis=0)) if np.linalg.norm(a-b)>1e-6]
        if len(keep)<3:
            return
        if polygon_normal(keep)@normal < 0:
            keep.reverse()
        designator = p if tree.planes[p][:3]@(normal@A)>0 else signed(p|LEAF)
        faces.append(Polygon(np.array(keep)@A,material,0,designator))

    cells={}
    for i,(x,x1) in enumerate(zip(X,X[1:])):
        for j,(y,y1) in enumerate(zip(Y,Y[1:])):
            h,dx,dy = cell_floor(x,y)
            cells[i,j] = (h,dx,dy)
    def at(i,j,x,y):
        if (i,j) not in cells:
            return ROOF
        h,dx,dy=cells[i,j]
        return h+dx*(x-X[i])+dy*(y-Y[j])

    branches={}
    for (i,j),(h,dx,dy) in cells.items():
        if h==ROOF:
            branches[i,j]=-1
            continue
        x,x1=X[i:i+2]
        y,y1=Y[j:j+2]
        corners=[(x,y),(x1,y),(x1,y1),(x,y1)]
        n=np.array([-dx,-dy,1.])
        floor=plane(n,h-dx*x-dy*y)
        roof=plane(UP,ROOF)
        face([[a,b,at(i,j,a,b)] for a,b in corners],n,floor)
        face([[a,b,ROOF] for a,b in corners],-UP,roof,16)
        branches[i,j]=node(floor,-1,node(roof,leaf(tree.leaf_count),-1))
        tree.leaf_count+=1
        for k,(di,dj) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
            a,b=corners[k],corners[(k+1)%4]
            ha,hb=at(i,j,*a),at(i,j,*b)
            ta,tb=at(i+di,j+dj,*a),at(i+di,j+dj,*b)
            opening=gates.get((x,y if dj<0 else y1,dj))
            if opening is not None:
                ha=hb=h+opening
            if max(ta-ha,tb-hb)<1e-6:
                continue
            if min(ta-ha,tb-hb)<-1e-6:
                raise ValueError(('Crossing gallery edges',a,b,ha,hb,ta,tb))
            axis=np.array([abs(di),abs(dj),0.])
            p=plane(axis,a[0] if di else a[1])
            face([[*a,ha],[*b,hb],[*b,tb],[*a,ta]],np.array([-di,-dj,0]),p,14)

    def divide(cuts,items,axis):
        if len(items)==1:
            return items[0]
        k=len(items)//2
        return node(plane(np.eye(3)[axis],cuts[k-1]),divide(cuts[:k-1],items[:k],axis),
                    divide(cuts[k:],items[k:],axis))
    columns=[divide(Y,[-1]+[branches[i,j] for j in range(len(Y)-1)]+[-1],1)
             for i in range(len(X)-1)]
    room=divide(X,[-1]+columns+[-1],0)
    tree.nodes[0][branch]=node(plane(np.array([0,1,0]),Y[0]),tree.nodes[0][branch],room)
    return faces

def expand(c):
    t,old=extract(c)
    A=axes(t)
    bores=[Passage(A,130.2,131.8,-6.55,0,HIGH,1.07),
           Passage(A,146.35,147.65,-4.5,0,LOW,1.65),
           Passage(A,130.2,131.8,9,20,HIGH,1.65,.695)]
    cuts=[]
    for box in bores:
        for k,(face,p) in enumerate(zip(box.faces,t.register_box_planes(box))):
            if k!=box.skip:
                face.plane=signed(p|LEAF)
                cuts.extend(solid_parts(t,face))
    walls=gallery(t,A)
    for box in bores:
        t.carve(box)
    print('New tree',t.check(),len(cuts),len(walls),flush=True)
    # The original cache has already been welded. Keep its plane identity
    # across the three new cuts, then rebuild adjacency and closed rings.
    collision=subtract_boxes(old,bores)+cuts+walls
    collision=limit_collision_edges(split_t_junctions(collision))
    return t,collision,cuts,walls,bores

def render_faces(c,bores,cuts,walls,A,extension=None):
    # Retain the operative Playtest 7 material records, including its HUD-era
    # shader fixes. Only triangles intersecting a bore need to be clipped.
    B=c.bsp
    indices=np.array(rows(c,B+0xf8,'3H'))
    _,lm=c.block(B+0x104,32,c.bptr)
    n,m=c.block(lm+20,256,c.bptr)
    groups=defaultdict(list)
    for i in range(n):
        r=m+256*i
        start,count=c.u32(r+20),c.u32(r+24)
        vertices=np.frombuffer(c.data,'<f4',14*c.u32(r+180),c.bptr(c.u32(r+228))).reshape(-1,14)
        batch=vertices[indices[start:start+count]].astype(float)
        possible=np.zeros(count,dtype=bool)
        for bore in bores:
            planes=np.array(bore.planes)
            dist=batch[:,:,:3]@planes[:,:3].T-planes[:,3]
            possible |= np.all(np.min(dist,axis=1)<=1e-6,axis=1)
        groups[i].extend(batch[~possible])
        parts=subtract_boxes([Polygon(v,i) for v in batch[possible]],bores)
        groups[i].extend(p.vertices for p in triangulate(parts))

    def add(points,mat,normal=None):
        normal=polygon_normal(points) if normal is None else normal
        along=A[0] if abs(normal@UP)>.9 else unit(np.cross(UP,normal))
        tangent=unit(along-normal*(normal@along))
        bitangent=unit(np.cross(normal,tangent))
        uv=np.stack([points@tangent,points@bitangent],axis=1)
        if mat in (12,13,14,15,25,27,28):
            uv=(uv-uv.min(axis=0))/np.maximum(np.ptp(uv,axis=0),.001)
        v=np.column_stack((points,np.tile(np.r_[normal,bitangent,tangent],(len(points),1)),uv))
        for tri in triangulate([Polygon(v[::-1],mat)]):
            groups[mat].append(tri.vertices)

    if extension is not None:
        extension(A,cuts,walls,add)
        return groups

    for p in cuts+walls:
        n=polygon_normal(p.vertices)
        x,y,z=p.vertices.mean(axis=0)@A.T
        if n[2]>.7:
            mat=17 if abs(n[2])>.99 else 8
        elif n[2]<-.7:
            mat=21
        elif z<-5 and y>0:
            mat=19
        else:
            mat=21 if abs(n@A[0])>.85 else 18
        add(p.vertices,mat,n)

    # Colored guide strips are flush insets. Red leads to the upper gate,
    # blue to the lower gate and green to the surface.
    def inset(lo,hi,z,y,sign,mat):
        q=np.array([[lo,y,z],[hi,y,z],[hi,y,z+.095],[lo,y,z+.095]])
        if sign>0:
            q=q[::-1]
        add(q@A,mat)
    for x0,x1,y,z,s,mat in [(130.2,131.8,.012,HIGH+1.15,1,27),
                              (146.35,147.65,.012,LOW+1.75,1,25),
                              (130.2,131.8,8.988,HIGH+1.78,-1,12)]:
        inset(x0,x1,z,y,s,mat)
    for x0,x1 in [(133,135.5),(137,139.5),(139.5,141),(141,143),(144.5,146.35),(147.65,149)]:
        inset(x0+.1,x1-.1,HIGH-.18,7.238,-1,28)
    # Panel ribs on the south wall separate the individual detention bays.
    for i in range(6):
        x=133.6+2*i
        for off in (.0,.23,.46,.69,.92,1.15):
            a=x+off
            q=np.array([[a,.014,HIGH+.1],[a,.014,ROOF-.24],
                        [a+.047,.014,ROOF-.24],[a+.047,.014,HIGH+.1]])
            add(q@A,22)
        inset(x,x+1.2,ROOF-.21,.013,1,27 if i<3 else 25)
    return groups


class Writer:
    """Grow the BSP down from its original virtual address.
    All new arrays are ahead of the old structure in the file. Its old
    internal pointers and all existing tag addresses remain stable.
    """
    def __init__(self,c):
        self.c=c
        self.addr=c.bsp_address
        self.chunks=[]

    def push(self,data):
        data=bytes(data)
        data+=bytes(-len(data)%4)
        self.addr-=len(data)
        self.chunks.append(data)
        return self.addr

    def block(self,off,data,stride):
        if len(data)%stride:
            raise ValueError('Misaligned BSP block')
        struct.pack_into('<3I',self.c.data,off,len(data)//stride,self.push(data),0)

    def seal(self):
        c=self.c
        header=c.data[2048:2072]
        size=c.bsp_address-self.addr+24
        if self.addr-24<0x40440000+c.tag_size:
            raise ValueError('Tag memory exhausted')
        _,bsp_ref=c.block(c.scenario+0x5a4,32,c.ptr)
        struct.pack_into('<III',c.data,bsp_ref,2048,c.bsp_size+size,self.addr-24)
        offsets=set()
        for name,g,m in c.tags():
            if g==0x6269746d:
                n,p=c.block(m+96,48,c.ptr)
                offsets.update(p+i*48+24 for i in range(n))
            if g==0x736e6421:
                n,p=c.block(m+152,72,c.ptr)
                for i in range(n):
                    count,q=c.block(p+72*i+60,124,c.ptr)
                    offsets.update(q+124*j+72 for j in range(count) if c.u32(q+124*j+64))
        for p in offsets:
            raw=c.u32(p)
            if not 2048+c.bsp_size<=raw<c.model:
                raise ValueError('Unexpected raw data address')
            struct.pack_into('<I',c.data,p,raw+size)
        struct.pack_into('<I',c.data,c.tag+20,c.model+size)
        struct.pack_into('<I',c.data,16,c.tag+size)
        struct.pack_into('<I',c.data,8,len(c.data)+size)
        c.data[2048:2048]=header+b''.join(reversed(self.chunks))
        c.tag+=size
        c.model+=size
        c.bsp_size+=size
        struct.pack_into('<I',c.data,100,c.checksum())
        return bytes(c.data)


def mesh(writer,groups,tree,arrays):
    c=writer.c
    B=c.bsp
    base=c.bptr(c.u32(B+0xb4))
    surfaces,edges,vertices,refs,nodes2=arrays
    chunks=[tree.nodes,tree.planes,tree.collision_leaves,refs,nodes2,surfaces,edges,vertices]
    for i,(fmt,records) in enumerate(zip(FORMATS,chunks)):
        row=struct.Struct('<'+fmt)
        writer.block(base+12*i,b''.join(row.pack(*r) for r in records),row.size)
    writer.block(B+0xbc,b'\x00\xff'*3*len(tree.nodes),6)
    writer.block(B+0x1e4,bytes(64 if tree.planes[p&MASK][2]*(-1 if p&LEAF else 1)>.7 else 0
                               for p,*_ in surfaces),1)
    _,lm=c.block(B+0x104,32,c.bptr)
    n,m=c.block(lm+20,256,c.bptr)
    triangles=[]
    indices=[]
    batches=[]
    for i in range(n):
        offset=m+i*256
        batch=np.array(groups[i],dtype='<f4')
        start,count=len(triangles),len(batch)
        if not 0<count*3<=65535:
            raise ValueError('Render material size invalid')
        struct.pack_into('<2I',c.data,offset+20,start,count)
        struct.pack_into('<2I',c.data,offset+180,count*3,batch.nbytes)
        struct.pack_into('<I',c.data,offset+216,batch.nbytes)
        struct.pack_into('<I',c.data,offset+228,writer.push(batch.tobytes()))
        indices.extend([0,i,count,*range(start,start+count)])
        triangles.extend(batch[:,:,:3])
        batches.append(np.arange(3*count,dtype='<u2').tobytes())
    total=len(triangles)
    if total>32767:
        raise ValueError('Too many render references per leaf')
    writer.block(B+0xf8,b''.join(batches),6)
    writer.block(B+0xe0,struct.pack('<6hi',-256,-256,-256,0,0,total,0)*tree.leaf_count,16)
    writer.block(B+0xec,b''.join(struct.pack('<2I',i,0) for i in range(total)),8)
    cl=c.bptr(c.u32(B+0x138))
    writer.block(cl+68,np.array(indices,dtype='<i4').tobytes(),4)
    sub=bytearray()
    for i in range(0,total,128):
        chunk=np.array(triangles[i:i+128])
        lo=chunk.min(axis=(0,1))-.01
        hi=chunk.max(axis=(0,1))+.01
        ids=np.arange(i,i+len(chunk),dtype='<i4')
        sub.extend(struct.pack('<6f3I',*np.stack([lo,hi],axis=1).flatten(),len(chunk),writer.push(ids.tobytes()),0))
    writer.block(cl+52,sub,36)
    return dict(triangles=total,subclusters=len(sub)//36,surfaces=len(surfaces),edges=len(edges))

def scenario(c,A):
    from basement_cache_visuals import BASE
    c.data[32:64]=b'chimera'.ljust(32,b'\0')
    name=c.ptr(c.u32(c.instances+16))
    old=b'levels\\bloodgulch_basement\\bloodgulch_basement'
    if c.data[name:name+len(old)]!=old:
        raise ValueError('Unexpected scenario name')
    c.data[name:name+len(old)]=b'levels\\chimera\\chimera'.ljust(len(old),b'\0')

    def extend(offset,stride,additional):
        field=c.scenario+offset
        n,start=c.block(field,stride,c.ptr)
        block=c.data[start:start+n*stride]
        for index,point in additional:
            row=c.data[start+stride*index:start+stride*(index+1)]
            struct.pack_into('<3f',row,64 if offset==0x384 else 0,*(point@A))
            if offset==0x354:
                look=np.array([139.,4.25,LOW])@A-point@A
                struct.pack_into('<f',row,12,np.arctan2(look[1],look[0]))
            block.extend(row)
        struct.pack_into('<3I',c.data,field,n+len(additional),BASE+len(c.data)-c.tag,0)
        c.data.extend(block)
        c.tag_size+=len(block)
        struct.pack_into('<I',c.data,20,c.tag_size)

    # Anchor the first KOTH objective in the yard so small matches converge
    # on the new zone. Other hills, bases, race flags and CTF spawns persist.
    n,flags=c.block(c.scenario+0x378,148,c.ptr)
    if n!=113:
        raise ValueError('Unexpected network objective count')
    for k,(dx,dy) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
        off=flags+148*(98+k)
        if struct.unpack_from('<hh',c.data,off+16)!=(8,0):
            raise ValueError('Missing original hill')
        struct.pack_into('<3f',c.data,off,*([139.5+.75*dx,4.5+.75*dy,LOW+.03]@A))
    extend(0x378,148,[(112,np.array([139.5,4.5,LOW+.15]))])
    starts=[(129.1,1.8,HIGH),(148.1,3.1,LOW),(132.,5.3,HIGH),(149.1,6.5,LOW),
            (135.,8.,HIGH),(147.5,8.15,HIGH),(136.2,1.5,MID),(141.9,1.25,LOW)]
    extend(0x354,52,[(78+i%2,np.array([x,y,z+.05])) for i,(x,y,z) in enumerate(starts)])
    extend(0x384,144,[(38,np.array([135.75,7.95,HIGH+.05])),
                      (37,np.array([145.6,3.6,LOW+.05]))])


def assemble(c,t,cuts,walls,bores,arr):
    A=axes(t)
    writer=Writer(c)
    groups=render_faces(c,bores,cuts,walls,A)
    stats=mesh(writer,groups,t,arr)
    scenario(c,A)
    output=writer.seal()
    check=Cache(output)
    stats.update(t.check(),bytes=len(output),bsp_bytes=check.bsp_size,
                 source_sha256=SOURCE,sha256=hashlib.sha256(output).hexdigest())
    return output,stats

def build(source):
    if hashlib.sha256(source).hexdigest()!=SOURCE:
        raise ValueError('Use the unmodified Blood Gulch Basement Playtest 7 map')
    c=Cache(source)
    t,polys,cuts,walls,bores=expand(c)
    return assemble(c,t,cuts,walls,bores,collision_arrays(t,polys))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.name!='chimera.map':
        parser.error('The internal scenario name requires chimera.map')
    output,stats=build(args.source.read_bytes())
    with args.output.open('xb') as handle:
        handle.write(output)
    print(json.dumps(stats,indent=2))
