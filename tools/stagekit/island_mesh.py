"""Indexed CE vertices: smooth ground/foliage, planar architecture, metres to Halo units."""
import math
from collections import defaultdict
from island_ground import elevation

def normalize(v):
    length=math.sqrt(sum(x*x for x in v))
    return tuple(x/length for x in v) if length>1e-12 else (0,0,1)

def indexed(scene):
    tree_grid=defaultdict(list)
    for tree in scene.tree_centers:tree_grid[int(tree[0]//8),int(tree[1]//8)].append(tree)
    def foliage_normal(p):
        x,y,z=p;cell=int(x//8),int(y//8)
        candidates=[t for dx in (-1,0,1) for dy in (-1,0,1) for t in tree_grid[cell[0]+dx,cell[1]+dy]]
        if not candidates:return (0,0,1)
        X,Y,Z,H=min(candidates,key=lambda t:(x-t[0])**2+(y-t[1])**2)
        return normalize((x-X,y-Y,(z-Z-H*.64)*.7))
    result=[]
    for material,faces in scene.faces.items():
        vertices=[];indices=[];lookup={}
        foliage=material.startswith('leaf') or material in ('pine','needle','crown','shrub','shrub_dark')
        grass=material.startswith('grass')
        terrain=material.startswith('meadow')
        for tri in faces:
            a,b,c=tri;u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
            flat=normalize(tuple(u[(k+1)%3]*v[(k+2)%3]-u[(k+2)%3]*v[(k+1)%3] for k in range(3)))
            axis=max(range(3),key=lambda k:abs(flat[k]));face=[]
            for p in tri:
                if terrain:
                    n=normalize((elevation(p[0]-1,p[1])-elevation(p[0]+1,p[1]),elevation(p[0],p[1]-1)-elevation(p[0],p[1]+1),2))
                elif foliage:n=foliage_normal(p)
                elif grass:n=(0,0,1)
                else:n=flat
                basis=(0,1,0) if axis==0 and not (foliage or grass or terrain) else (1,0,0)
                dot=sum(a*b for a,b in zip(n,basis));t=normalize(tuple(basis[k]-dot*n[k] for k in range(3)))
                bn=tuple(n[(k+1)%3]*t[(k+2)%3]-n[(k+2)%3]*t[(k+1)%3] for k in range(3))
                scale=4 if terrain else 1.5 if foliage or grass else 2
                uv=((p[0]+4000)/8000,(p[1]+4000)/8000) if terrain else (p[0]/scale,p[1]/scale) if foliage else ((p[1] if axis==0 else p[0])/scale,(p[1] if axis==2 else p[2])/scale)
                values=tuple(float(f'{q:.5f}') for q in p)+tuple(round(q,6) for q in (*n,*bn,*t,*uv))
                if values not in lookup:lookup[values]=len(vertices);vertices.append(values)
                face.append(lookup[values])
            indices.append(tuple(face))
        if len(vertices)>65535:raise ValueError(f'{material} exceeds 16-bit vertex indices: {len(vertices)}')
        result.append((vertices,indices))
    return result
