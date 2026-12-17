"""Static two-way Warthog fit and grade checks on a serialized Chimera cache.

Use the actual tire and bumper offsets. This is a slow approach on a rigid
chassis, without momentum, suspension, dynamic objects or steering physics.
"""
import struct
from pathlib import Path

import numpy as np
from basement_cache_visuals import Cache
from chimera import axes, extract, triangulate


def mass_points(cache):
    for name, kind, offset in cache.tags():
        if name == r'vehicles\warthog\warthog' and kind == int.from_bytes(b'phys', 'big'):
            count, pos = cache.block(offset + 116, 128, cache.ptr)
            return np.array([struct.unpack_from('<3f36xf', cache.data, pos + i*128 + 56)
                             for i in range(count)])
    raise ValueError("Missing vehicle physics")


def check_vehicles(cache, strict=True):
    tree, faces = extract(cache)
    basis = axes(tree)
    points = mass_points(cache)
    if points.shape != (15, 4) or not np.allclose(points[-4:, 3], .26, atol=.005):
        raise ValueError("Unexpected chassis")
    # Winding points into air. Interpolate the lowest road surface in each
    # gate's height band, independently of the route's authored centre line.
    tris = np.array([f.vertices @ basis.T for f in triangulate(faces)])
    normals = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
    totals = {}
    for label, x, start, base in [('red',96.125,16.,1.),('amber',134.,18.,1.),
                                  ('blue',170.875,14.,0.)]:
        valid = ((normals[:,2] > 1e-6) & (tris[:,:,0].min(1) < x+2)
                 & (tris[:,:,0].max(1) > x-2) & (tris[:,:,1].max(1) > start-2)
                 & (tris[:,:,1].min(1) < 50))
        fs = tris[valid]

        def floor(xq, yq):
            h = np.full_like(xq, np.inf)
            for a,b,c in fs:
                u, v = b-a, c-a
                d = u[0]*v[1]-v[0]*u[1]
                i = ((xq-a[0])*v[1]-(yq-a[1])*v[0])/d
                j = ((yq-a[1])*u[0]-(xq-a[0])*u[1])/d
                z = a[2]+i*u[2]+j*v[2]
                mask = (i>=-1e-5)&(j>=-1e-5)&(i+j<=1.00001)&(z>base)
                h[mask] = np.minimum(h[mask], z[mask])
            if not np.all(np.isfinite(h)):
                raise ValueError((label,"road discontinuity",xq[~np.isfinite(h)][:3],yq[~np.isfinite(h)][:3]))
            return h

        y = np.arange(start,48.001,.05)
        results=[]
        for sign in (1,-1):
            for shift in (-.65,0,.65):
                # A gentle drift into the entrance exercises lateral clearance.
                xx=x+shift*np.clip((y-start)/6,0,1)
                px=xx[:,None]-sign*points[:,1]
                py=y[:,None]+sign*points[:,0]
                road=floor(px,py)
                tires=road[:,-4:]
                rise=(tires[:,2:].mean(1)-tires[:,:2].mean(1))/1.3
                roll=(tires[:,::2].mean(1)-tires[:,1::2].mean(1))/.76
                scale=np.sqrt(1+rise**2+roll**2)
                level=tires.mean(1)-rise*.02
                predicted=level[:,None]+rise[:,None]*points[:,0]+roll[:,None]*points[:,1]
                gap=(predicted-road)/scale[:,None]+points[:,2]-points[:,3]+.07
                # Check the roof and both sides of the occupied vehicle.
                for i in range(0,len(y),4):
                    for j in (0,1,8,9,10,11,12,13,14):
                        side=np.sign(points[j,1])*points[j,3]
                        probe=[px[i,j]-sign*side,py[i,j],predicted[i,j]+.65+points[j,2]]
                        if tree.point(probe@basis)==-1:
                            raise ValueError((label, "blocked", probe))
                results.append([abs(rise).max(), abs(roll).max(), gap[:,:11].min()])
        grade,bank=np.max(results,axis=0)[:2]
        clearance=np.min(results,axis=0)[2]
        totals[label]=dict(positions=len(y)*len(results),max_grade=round(float(grade),3),
                           max_bank=round(float(bank),3),min_hull_gap=round(float(clearance),3))
        if strict and (grade>.45 or bank>.25 or clearance<0):
            raise ValueError((label,totals[label]))
    return totals


if __name__=='__main__':
    import sys
    print(check_vehicles(Cache(Path(sys.argv[1]).read_bytes()),'--measure' not in sys.argv))
