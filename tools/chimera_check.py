"""Inspect the finished CE bytes, independently of the builder's design coordinates."""
import argparse
import json
import struct
from collections import defaultdict,deque
from pathlib import Path
import numpy as np
from chimera import Cache, extract, axes, rows, MASK, triangulate
from splice_bsp import validate_collision_rings


def check_render(c):
    tris=np.array(rows(c,c.bsp+248,'3H'))
    points=np.full((len(tris),3,3),np.nan)
    _,lm=c.block(c.bsp+260,32,c.bptr)
    count,p=c.block(lm+20,256,c.bptr)
    for m in range(p,p+count*256,256):
        first,n=struct.unpack_from('<II',c.data,m+20)
        v=np.frombuffer(c.data,'<f4',c.u32(m+180)*14,c.bptr(c.u32(m+228))).reshape(-1,14)
        faces=v[tris[first:first+n]]
        pts=faces[:,:,:3].astype(float)
        normal=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
        dot=(normal*faces[:,:,3:6].mean(axis=1)).sum(axis=1)
        if np.any(dot>np.maximum(.9*np.linalg.norm(normal,axis=1),1e-10)):
            raise ValueError(('Backwards render surface',first+np.argmax(dot)))
        points[first:first+n]=pts
    if not np.all(np.isfinite(points)):
        raise ValueError('Bad geometry')
    cl=c.bptr(c.u32(c.bsp+0x138))
    seen=[]
    for sub in rows(c,cl+52,'6f3I'):
        a,b=np.array(sub[:6]).reshape(3,2).T
        n,ptr=sub[6:8]
        ids=np.frombuffer(c.data,'<i4',n,c.bptr(ptr))
        if not 0<n<=128 or (points[ids]<a).any() or (points[ids]>b).any():
            raise ValueError('Subcluster bounds')
        seen.extend(ids)
    if sorted(seen)!=list(range(len(tris))):
        raise ValueError('Uncovered triangles')
    return points


def check(c, first_pickup=None, *, first_spawn=None, routes=None, objectives=()):
    t,polys=extract(c)
    A=axes(t)
    col=c.bptr(c.u32(c.bsp+180))
    surfaces,edges,vertices=[rows(c,col+o,fmt) for o,fmt in [(60,'iiBbh'),(72,'6i'),(84,'3fi')]]
    validate_collision_rings(surfaces,edges,vertices)
    walk=rows(c,c.bsp+0x1e4,'B')
    if len(walk)!=len(polys):
        raise ValueError('Missing path data')
    links=defaultdict(set)
    for a,b,_,_,l,r in edges:
        if walk[l][0]&64 and walk[r][0]&64:
            links[l].add(r)
            links[r].add(l)
    # Identify the surface under each test point in the serialized mesh.
    triangles=[(i,f.vertices@A.T) for i,p in enumerate(polys) if walk[i][0]&64 for f in triangulate([p])]
    ids=np.array([i for i,_ in triangles])
    pts=np.array([f for _,f in triangles])
    a=pts[:,0]
    b=pts[:,1]-a
    d=pts[:,2]-a
    det=b[:,0]*d[:,1]-b[:,1]*d[:,0]
    def ground(x,y,h):
        dx,dy=x-a[:,0],y-a[:,1]
        s=(dx*d[:,1]-dy*d[:,0])/det
        u=(b[:,0]*dy-b[:,1]*dx)/det
        z=a[:,2]+s*b[:,2]+u*d[:,2]
        choices=np.flatnonzero((s>=-1e-5)&(u>=-1e-5)&(s+u<=1.00001)&(abs(z-h)<.32))
        if not len(choices):
            raise ValueError(('Missing walkable floor',x,y,h))
        i=choices[np.argmin(np.abs(z[choices]-h))]
        return int(ids[i]),float(z[i])
    visible=check_render(c)
    anchors={}
    def line_clear(start,end):
        origin=start@A
        ray=(end-start)@A
        a=visible[:,0]
        b=visible[:,1]-a
        e=visible[:,2]-a
        cross=np.cross(ray,e)
        den=(cross*b).sum(axis=1)
        den[abs(den)<1.e-11]=np.nan
        s=origin-a
        u=(s*cross).sum(axis=1)/den
        q=np.cross(s,b)
        v=(q@ray)/den
        dist=(q*e).sum(axis=1)/den
        ids=np.flatnonzero((dist>.00001)&(dist<.99999)&(u>=0)&(v>=0)&(u+v<=1))
        if len(ids):
            raise ValueError(('Visual obstruction',start,end,ids[:5],visible[ids[0]]@A.T))
    def clear(x,y,z):
        sid,h=ground(x,y,z)
        for dz in (.22,.44,.69):
            for dx,dy in ((0,0),(.205,0),(-.205,0),(0,.205),(0,-.205)):
                point=[x+dx,y+dy,h+dz]@A
                if t.point(point)==-1:
                    raise ValueError(('Blocked',x,y,h,dx,dy,dz))
        if t.point([x,y,h-.025]@A)!=-1:
            raise ValueError(('Missing solid floor',x,y,h))
        return sid,h
    H,L=-4.298,-6.954
    paths={
        'west':[(131,-7.1,H),(131,1.75,H),(133,1.75,H),(135.5,1.75,-5.626),
                (137,1.75,-5.626),(139.5,1.75,L),(139.5,4.5,L)],
        'east':[(147,-5.25,L),(147,2.2,L),(139.5,2.2,L),(139.5,4.5,L)],
        'surface':[(131,19.25,2.35),(131,18,1.85),(131,9,H),(131,7.75,H),
                   (143.75,7.75,H),(143.75,7.25,H),(143.75,2.5,L),(143.75,2.2,L),
                   (139.5,2.2,L),(139.5,4.5,L)]}
    paths.update(routes or {})
    samples=0
    for name,route in paths.items():
        previous=None
        for p,q in zip(route,route[1:]):
            if name in (routes or {}) or min(p[1],q[1])<18:
                for height in (.31,.57):
                    line_clear(np.add(p,[0,0,height]),np.add(q,[0,0,height]))
            for x,y,z in np.linspace(p,q,int(np.linalg.norm(np.subtract(q,p))/.075)+2):
                sid,h=clear(x,y,z)
                if previous is not None and abs(previous-h)>.14:
                    raise ValueError(('Unexpected step',x,y,h,previous))
                previous=h
                anchors.setdefault(name,sid)
                samples+=1
    n,start=c.block(c.scenario+0x354,52,c.ptr)
    for i in range(n-8 if first_spawn is None else first_spawn,n):
        pos=struct.unpack_from('<3f',c.data,start+i*52)@A.T
        anchors['spawn%d'%i]=clear(*pos)[0]
    _,flags=c.block(c.scenario+0x378,148,c.ptr)
    for i in [0,1,103,108,*objectives]:
        xyz=struct.unpack_from('<3f',c.data,flags+148*i)@A.T
        anchors['objective%d'%i]=ground(*xyz)[0]
    if first_pickup is not None:
        count,p=c.block(c.scenario+0x384,144,c.ptr)
        positions=[]
        for i in range(first_pickup,count):
            pos=struct.unpack_from('<3f',c.data,p+i*144+64)@A.T
            x,y,z=pos
            if any(np.linalg.norm(pos-q)<.30 for q in positions):
                raise ValueError(('Overlapping pickups',i))
            positions.append(pos)
            sid,h=clear(x,y,z)
            if abs(z-h-.05)>.003:
                raise ValueError(('Misplaced pickup',i,pos,h))
            for angle in np.arange(16)*np.pi/8:
                u,v=x+.30*np.cos(angle),y+.30*np.sin(angle)
                if abs(ground(u,v,h)[1]-h)>.015:
                    raise ValueError(('Pickup at ledge',i))
                for dz in (.05,.32,.69):
                    if t.point([u,v,h+dz]@A)==-1:
                        raise ValueError(('Pickup against obstacle',i))
            anchors['pickup%d'%i]=sid
    target=ground(139.5,4.5,L)[0]
    distance={target:0}
    queue=deque([target])
    while queue:
        sid=queue.popleft()
        for nxt in links[sid]:
            if nxt not in distance:
                distance[nxt]=distance[sid]+1
                queue.append(nxt)
    for name,sid in anchors.items():
        if sid not in distance:
            raise ValueError(('Isolated floor',name,sid))
    return dict(verified_render_triangles=len(visible),route_samples=samples,
                walkable_edges_to_yard={name:distance[sid] for name,sid in anchors.items()},
                connected_walkable_surfaces=len(distance),engine_playtest=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('map',type=Path)
    args=p.parse_args()
    print(json.dumps(check(Cache(args.map.read_bytes())),indent=2))
