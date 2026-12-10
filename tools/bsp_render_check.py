"""Check exported render indices and visibility bounds before compiling a map."""
import argparse
import json
import numpy as np
from map_splice import read_bsp, VERTEX


def check(tag):
    bsp=tag.data.tagdata
    triangles=[None]*len(bsp.surfaces.STEPTREE)
    for lightmap in bsp.lightmaps.STEPTREE:
        for material in lightmap.materials.STEPTREE:
            raw=material.uncompressed_vertices.data
            size=material.vertices_count*VERTEX.size
            if size>len(raw):raise ValueError('Truncated render vertices')
            vertices=np.array(list(VERTEX.iter_unpack(raw[:size])))
            for index in range(material.surfaces,material.surfaces+material.surface_count):
                if not 0<=index<len(triangles) or triangles[index] is not None:
                    raise ValueError('Overlapping or invalid material surface range')
                ids=list(bsp.surfaces.STEPTREE[index])
                if min(ids)<0 or max(ids)>=len(vertices):raise ValueError('Invalid render vertex index')
                triangles[index]=vertices[ids,:3]
                face=vertices[ids]
                normal=np.cross(face[1,:3]-face[0,:3],face[2,:3]-face[0,:3])
                length=np.linalg.norm(normal)
                # Halo's D3DCULL_CCW draws clockwise fronts. Flat authored
                # normals must oppose the geometric cross product; collision
                # polygons use the opposite winding and cannot be copied as-is.
                if length>1e-10 and np.dot(normal/length,face[:,3:6].mean(axis=0))>.9:
                    raise ValueError(f'Render surface {index} faces away from its lighting normal')
    if any(t is None for t in triangles):raise ValueError('Render surface has no material')
    covered=set();count=0
    for cluster in bsp.clusters.STEPTREE:
        for sub in cluster.subclusters.STEPTREE:
            count+=1
            low=np.array([sub.world_bounds_x[0],sub.world_bounds_y[0],sub.world_bounds_z[0]])
            high=np.array([sub.world_bounds_x[1],sub.world_bounds_y[1],sub.world_bounds_z[1]])
            if not np.isfinite([low,high]).all() or np.any(low>high):
                raise ValueError('Invalid visibility bounds')
            for entry in sub.surface_indices.STEPTREE:
                index=entry[0]
                if not 0<=index<len(triangles):raise ValueError('Invalid visibility surface index')
                points=triangles[index]
                if not np.isfinite(points).all():raise ValueError('Non-finite render vertex')
                if np.any(points<low-1e-4) or np.any(points>high+1e-4):
                    raise ValueError(f'Surface {index} is outside subcluster {count-1} bounds')
                covered.add(index)
    if len(covered)!=len(triangles):raise ValueError('Render surfaces missing from visibility groups')
    return dict(render_triangles=len(triangles),subclusters=count,covered_surfaces=len(covered))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bsp')
    args=parser.parse_args()
    print(json.dumps(check(read_bsp(args.bsp)),indent=2))
