"""Add Highline, an outdoor quarry with three entrances, to Chimera Playtest 2."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from basement_cache_visuals import BASE, Cache
from chimera import (Passage, Writer, axes, district, extract, mesh, render_faces, solid_parts)
from map_splice import (limit_collision_edges, polygon_normal, split_t_junctions, subtract_boxes)
from splice_bsp import LEAF, collision_arrays, signed

SOURCE='9758ea5af3bac1649c13ca13b2ec15f84c26191a54a278b3d0afa9eac83fc95d'
SKY=23.0
# Local coordinates along the north rim. Each cut starts in the open and
# meets the original terrain before the rock face, without a step.
GATES=[(93.25,99.,17.,2.55,6.,4.5),(131.5,137.,17.,2.34,4.25,4.5),
       (168.,173.75,13.,1.28,2.,4.5)]
X=[89,92,93.25,99.,101,106,110,114,119,122,126,129,131.5,137,
   141,145,148,153,156,158,162,166,168.,173.75,176,179]
Y=[34,37,40,43,46,50,53,57,60,63,67]
# Loading bays, switch houses and rock buttresses. Heights above local grade.
BLOCKS={(92,40):2.2,(101,43):3,(106,37):1.6,(110,50):1.8,(119,40):3.1,
        (122,50):2.2,(126,43):1.4,(137,50):1.4,(141,43):2.2,(148,40):3.1,
        (153,50):1.8,(156,37):1.6,(166,43):3,(173.75,53):2.2,
        (114,57):3,(126,60):1.5,(141,57):1.5,(148,63):3,
        (89,53):5,(92,63):6,(110,63):5,(129,63):6,(156,63):5,(176,57):6,
        (89,34):4,(176,34):4,(114,34):2,(145,34):2}


def grade(x,y):
    if x==131.5 and y<43:
        return 4.25,0,0
    if x>=166:
        z=2.
    elif x>=158:
        return 6-(x-158)*.5,-.5,0
    elif y>=57 and 101<=x<114:
        return 6+(x-101)*.25,.25,0
    elif y>=57 and 148<=x<158:
        return 9.25-(x-148)*.325,-.325,0
    elif y>=57 and 114<=x<148:
        z=9.25
    elif 43<=y<53 and 114<=x<153:
        if x<119:
            return 6,-.35,0
        if x>=148:
            return 4.25,.35,0
        z=4.25
    else:
        z=6.
    return z+BLOCKS.get((x,y),0),0,0


def single_gate_split(tree, boundary):
    """Remove repeated tests of the quarry's entrance plane after carving.

    The vector traversal includes the split point in both child intervals.
    Testing it again at the end cap can visit a zero-length solid leaf on
    the far side. The lookup then treats the lintel as a full-height wall.
    Discard only decisions already made by the ancestor on the same plane.
    """
    old = tree.nodes
    nodes = []
    plane = np.asarray(tree.planes[boundary], dtype=np.float32)

    def visit(index, side=None):
        if index < 0:
            return index
        k, back, front = old[index]
        candidate = np.asarray(tree.planes[k], dtype=np.float32)
        same = np.array_equal(candidate, plane)
        reversed_plane = np.array_equal(candidate, -plane)
        if same or reversed_plane:
            if side is not None:
                return visit(front if side == same else back, side)
            below, above = reversed_plane, same
        else:
            below = above = side
        out = len(nodes)
        nodes.append(None)
        nodes[out] = [k, visit(back, below), visit(front, above)]
        return out

    visit(0)
    tree.nodes = nodes


def carve(c):
    t,old=extract(c)
    A=axes(t)
    if np.max(np.vstack([p.vertices for p in old])@A[1])>=Y[0]:
        raise ValueError('Rim overlaps original map')
    bores=[]
    doors={}
    cuts=[]
    for lo,hi,y,z,end,height in GATES:
        bore=Passage(A,lo,hi,y,Y[0],z,height,(end-z)/(Y[0]-y))
        bores.append(bore)
        doors[lo,Y[0],-1]=height
        for k,(face,p) in enumerate(zip(bore.faces,t.register_box_planes(bore))):
            if k==3:
                continue
            face.plane=signed(p|LEAF)
            cuts.extend(solid_parts(t,face))
    walls=district(t,A,X,Y,SKY,grade,doors,2)
    for bore in bores:
        t.carve(bore)
    boundary = t.nodes[t.nodes[0][2]][0]
    if not np.allclose(t.planes[boundary], np.r_[A[1],Y[0]]):
        raise ValueError("Quarry split moved")
    single_gate_split(t, boundary)
    print('Carved',len(cuts),len(walls),t.check(),flush=True)
    polys=subtract_boxes(old,bores)+cuts+walls
    polys=limit_collision_edges(split_t_junctions(polys))
    return t,polys,bores,cuts,walls


LIGHTS=(27,14,25)


def paint(A,cuts,walls,add):
    for p in cuts:
        n=polygon_normal(p.vertices)
        add(p.vertices,8 if n[2]>.7 else 21 if n[2]<-.7 else 18,n)
    for p in walls:
        n=polygon_normal(p.vertices)
        v=p.vertices@A.T
        x,y,z=v.mean(axis=0)
        if n[2]<-.9:  # Sky, no painted roof
            continue
        if n[2]>.7:
            if n[2]<.999:
                mat=9
            elif (v[:,0].min().round(3),v[:,1].min().round(3)) in BLOCKS:
                mat=6
            elif y>=57 and 114<x<148 or z<4.5 and 119<x<148:
                mat=17
            else:
                mat=2
        elif v[:,2].max()>SKY-.1:
            mat=0
        elif y>=57:
            mat=19
        else:
            mat=21 if abs(n@A[0])>.85 else 23
        add(p.vertices,mat,n)

    def band(x,u,y,z,h,material):
        add(np.array([[x,y,z],[x,y,z+h],[u,y,z+h],[u,y,z]])@A,material)

    for (x,u,y,z,end,height),lamp in zip(GATES,LIGHTS):
        # Color-coded lintels and a line of short marker lights in each pass.
        band(x-.35,u+.35,34.01,end+height,.58,22)
        band(x,u,34.02,end+height+.12,.26,lamp)
        for a in (x-.25,u+.09):
            band(a,a+.16,34.015,end+.12,height-.12,lamp)
        for j in range(23,34,2):
            h=z+(end-z)*(j-y)/(34-y)+.82
            for side in (x+.012,u-.012):
                q=np.array([[side,j,h],[side,j+.92,h],[side,j+.92,h+.13],[side,j,h+.13]])
                add((q if side<u-.1 else q[::-1])@A,lamp)
    for i in range(12):
        x=114.35+i*2.8
        q=np.array([[x,56.986,8.95],[x+1.65,56.986,8.95],
                    [x+1.65,56.986,9.07],[x,56.986,9.07]])
        add(q@A,LIGHTS[i//4])
    # The center ring sits on the low concrete apron.
    for i in range(24):
        a,b=np.pi*i/12,np.pi*(i+.84)/12
        add(np.array([[133.5+r*np.cos(t),48+r*np.sin(t),4.265]
                      for t,r in [(a,2.45),(a,2.58),(b,2.58),(b,2.45)]])@A,14)


STARTS=[(93,38,6),(99,54,6),(108,48,6),(121,59,9.25),(128,47,4.25),
        (139,47,4.25),(146,62,9.25),(155,54,6),(169,39,2),(174,48,2)]
SUPPLIES=[(9,93,45,6),(9,174,44,2),(9,135,61,9.25),
          (2,99,39,6),(3,168,41,2),(3,120,62,9.25),(2,147,60,9.25),
          (19,131,52,4.25),(19,139,45,4.25),
          (11,105,48,6),(25,155,47,6),(25,125,54,6),(11,143,54,6)]


def scenario(c,A):
    def extend(offset,stride,records):
        field=c.scenario+offset
        n,start=c.block(field,stride,c.ptr)
        block=c.data[start:start+n*stride]
        for index,point in records:
            row=c.data[start+stride*index:start+stride*(index+1)]
            struct.pack_into('<3f',row,64 if offset==0x384 else 0,*(point@A))
            if offset==0x354:
                look=([133.5,48.,4.25]-point)@A
                struct.pack_into('<f',row,12,np.arctan2(look[1],look[0]))
            elif offset==0x384:
                struct.pack_into('<h',row,14,45 if index==9 else 30)
            block.extend(row)
        struct.pack_into('<3I',c.data,field,len(block)//stride,BASE+len(c.data)-c.tag,0)
        c.data.extend(block)
        c.tag_size+=len(block)
        struct.pack_into('<I',c.data,20,c.tag_size)

    # Keep all six original hills, rotating the yard into slot 6.
    extend(0x378,148,[(98+i,np.array([133.5+dx,48+dy,4.28]))
                      for i,(dx,dy) in enumerate([(-2,-2),(2,-2),(2,2),(-2,2)])])
    _,flags=c.block(c.scenario+0x378,148,c.ptr)
    for i in range(98,102):
        struct.pack_into('<h',c.data,flags+148*i+18,6)
    extend(0x354,52,[(80+i%2,np.array([x,y,z+.05])) for i,(x,y,z) in enumerate(STARTS)])
    extend(0x384,144,[(i,np.array([x+dx,y,z+.05])) for i,x,y,z in SUPPLIES
                       for dx in ((-.16,.16) if i in (11,25) else (0.,))])


def assemble(c,t,b,cut,w,arr):
    A=axes(t)
    writer=Writer(c)
    groups=render_faces(c,b,cut,w,A,paint)
    stats=mesh(writer,groups,t,arr)
    bounds=np.array(struct.unpack_from('<6f',c.data,c.bsp+0xc8)).reshape(3,2)
    points=np.vstack([p.vertices for p in w])
    bounds[:,0]=np.minimum(bounds[:,0],points.min(axis=0)-.05)
    bounds[:,1]=np.maximum(bounds[:,1],points.max(axis=0)+.05)
    struct.pack_into('<6f',c.data,c.bsp+0xc8,*bounds.flatten())
    scenario(c,A)
    output=writer.seal()
    Cache(output)
    stats.update(t.check(),bytes=len(output),sha256=hashlib.sha256(output).hexdigest())
    return output,stats


ROUTES={
    'red_pass':[(96,18,2.34),(96,20,2.83),(96,22,3.57),(96,34,6),(96,48,6)],
    'amber_pass':[(133.375,18,2.07),(133.375,20,2.677),(133.375,21,2.789),
                  (133.375,34,4.25),(133.375,37,4.25),(133.375,40,4.25),
                  (133.375,43,4.25),(133.375,48,4.25)],
    'blue_pass':[(171,15,.72),(171,17,.78),(171,19,1.46),(171,34,2),(171,48,2)],
    'quarry':[(96,48,6),(114,48,6),(119,48,4.25),(148,48,4.25),
              (153,48,6),(158,48,6),(166,48,2),(171,48,2)],
    'ridge':[(96,48,6),(96,61,6),(101,61,6),(114,61,9.25),(120,61,9.25),
             (120,58,9.25),(138,58,9.25),(138,61,9.25),(148,61,9.25),
             (158,61,6),(166,61,2),(171,61,2),(171,48,2)]}


def verify(data):
    from chimera_check import check
    from chimera_vehicle import check_vehicles
    c=Cache(data)
    if c.checksum()!=c.u32(100):
        raise ValueError('Bad cache checksum')
    n,p=c.block(c.scenario+0x378,148,c.ptr)
    if n!=118 or any(struct.unpack_from('<hh',c.data,p+148*i+16)!=(8,0)
                     for i in range(114,118)):
        raise ValueError('Missing Highline hill')
    report=check(c,first_pickup=41,first_spawn=80,routes=ROUTES,objectives=range(114,118))
    report["vehicle_clearance"]=check_vehicles(c)
    return report


def build(data):
    if hashlib.sha256(data).hexdigest()!=SOURCE:
        raise ValueError('Expected unmodified Chimera Playtest 2')
    c=Cache(data)
    t,polys,b,cut,w=carve(c)
    output,stats=assemble(c,t,b,cut,w,collision_arrays(t,polys))
    stats.update(verify(output))
    return output,stats


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('dest',type=Path)
    args=p.parse_args()
    if args.dest.exists():
        p.error('Choose an unused output file')
    result,report=build(args.source.read_bytes())
    with args.dest.open('xb') as f:
        f.write(result)
    print(json.dumps(report,indent=2))
