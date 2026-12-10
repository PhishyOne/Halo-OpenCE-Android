"""Rebuild a single BSP tag around original geometry and explicitly carved air.

The initial prototype uses one conservative visibility cluster and no baked
lightmaps. It is intended for traversal qualification, not a finished art pass.
"""
import copy
import math
import struct
from collections import defaultdict

import numpy as np

from map_splice import Polygon, split_polygon, EPS, unit, triangulate, polygon_normal

LEAF = 1 << 31
MASK = LEAF-1


def signed(value):
    return value-2**32 if value >= LEAF else value


def leaf(index):
    return signed(LEAF | index)


def set_rows(block, rows):
    del block.STEPTREE[:]
    for row in rows:
        block.STEPTREE.append()
        entry=block.STEPTREE[-1]
        if not hasattr(entry,'__len__'):
            if len(row)!=1:raise ValueError('Scalar block needs one value')
            block.STEPTREE[-1]=row[0]
        else:
            for index,value in enumerate(row):
                if hasattr(entry[index],'data'):
                    entry[index].data=value
                else:
                    entry[index]=value


def clip_volume(faces, plane, front):
    out, cap = [], []
    for face in faces:
        halves=split_polygon(Polygon(face,0),plane)
        part=halves[bool(front)]
        if part is not None:
            out.append(part.vertices)
            cap.extend(v for v in part.vertices
                       if abs(np.dot(v[:3],plane[:3])-plane[3]) < 2*EPS)
    unique={tuple(np.round(p,8)):p for p in cap}
    if len(unique)>=3:
        points=np.array(list(unique.values())); center=points.mean(axis=0)
        normal=unit(plane[:3]); tangent=unit(points[0]-center)
        bitangent=np.cross(normal,tangent)
        angles=np.arctan2((points-center)@bitangent,(points-center)@tangent)
        out.append(points[np.argsort(angles)])
    return out


class AirTree:
    def __init__(self, blood, donor, rotation, translation):
        a=blood.data.tagdata.collision_bsp.STEPTREE[0]
        b=donor.data.tagdata.collision_bsp.STEPTREE[0]
        self.planes=[np.array(list(p)) for p in a.planes.STEPTREE]
        po=len(self.planes)
        for p in b.planes.STEPTREE:
            n=rotation@np.array(list(p)[:3])
            self.planes.append(np.r_[n,p.d+np.dot(n,translation)])
        self.nodes=[None]
        self.carved_plane_ids=set()
        self.leaf_count=len(a.leaves.STEPTREE)+len(b.leaves.STEPTREE)
        ao=1;bo=ao+len(a.bsp3d_nodes.STEPTREE)
        for c,no,pl,lo in ((a,ao,0,0),(b,bo,po,len(a.leaves.STEPTREE))):
            def remap(i):
                return i+no if i>=0 else -1 if i==-1 else leaf((i&MASK)+lo)
            for n in c.bsp3d_nodes.STEPTREE:
                self.nodes.append([n.plane+pl,remap(n.back_child),remap(n.front_child)])
        # Both input playable spaces lie on opposite sides of this plane.
        # Blood Gulch's lowest geometry is above -.35; donor roof is at -1.5.
        self.planes.append(np.array([0.,0.,1.,-.5]))
        self.nodes[0]=[len(self.planes)-1,bo,ao]

    def register_box_planes(self,box):
        plane_ids=[]
        for plane in box.planes:
            matches=np.flatnonzero(np.max(np.abs(np.asarray(self.planes)-plane),axis=1)<EPS) if self.planes else []
            if len(matches):index=int(matches[0])
            else:index=len(self.planes);self.planes.append(plane)
            plane_ids.append(index);self.carved_plane_ids.add(index)
        return plane_ids

    def carve(self,box):
        plane_ids=self.register_box_planes(box)
        target_leaf=leaf(self.leaf_count);self.leaf_count+=1
        volume=[p.vertices for p in box.polygons(0)]
        def classifier():
            first=len(self.nodes)
            for i in range(6):
                self.nodes.append([plane_ids[i],first+i+1 if i<5 else target_leaf,-1])
            return first
        def visit(index,region,depth):
            if index<0:
                return classifier() if index==-1 else index
            if depth>=120:
                raise ValueError('Carve would exceed BSP traversal depth')
            points=np.concatenate(region)
            node=self.nodes[index]
            plane=self.planes[node[0]]
            distance=points@plane[:3]-plane[3]
            if max(distance)<=EPS:
                node[1]=visit(node[1],region,depth+1)
            elif min(distance)>=-EPS:
                node[2]=visit(node[2],region,depth+1)
            else:
                for side in (0,1):
                    clipped=clip_volume(region,plane,side)
                    if clipped:node[1+side]=visit(node[1+side],clipped,depth+1)
            return index
        visit(0,volume,0)

    def point(self,point):
        i=0;depth=0
        while i>=0:
            depth+=1
            if depth>128:raise ValueError('BSP traversal too deep')
            p,back,front=self.nodes[i];plane=self.planes[p]
            i=front if np.dot(plane[:3],point)>=plane[3] else back
        return i

    def check(self):
        stack=[(0,0)];seen=set();max_depth=0
        while stack:
            i,d=stack.pop()
            if i<0:
                if i!=-1 and (i&MASK)>=self.leaf_count:raise ValueError('Invalid leaf')
                continue
            if i in seen:raise ValueError('Shared or cyclic 3D node')
            seen.add(i);max_depth=max(max_depth,d)
            if d>=128 or i>=len(self.nodes):raise ValueError('Invalid BSP tree')
            p,b,f=self.nodes[i]
            if p<0 or p>=len(self.planes):raise ValueError('Invalid plane')
            stack.extend(((b,d+1),(f,d+1)))
        return dict(nodes=len(self.nodes),reachable_nodes=len(seen),leaves=self.leaf_count,max_depth=max_depth)


def collision_arrays(tree,polygons):
    surfaces=[];edges=[];vertices=[];vertex_ids={};edge_ids=defaultdict(list);groups=defaultdict(list)
    for sid,poly in enumerate(polygons):
        p=poly.vertices
        designator=poly.plane
        if designator==-1:
            n=polygon_normal(p)
            distance=np.dot(n,p[0])
            # Collision queries match the exact BSP3D plane designator, not
            # merely an equivalent geometric plane. Carved walls must refer
            # to the classifier plane that introduced their air boundary.
            planes=np.asarray(tree.planes)
            same=np.max(np.abs(planes[:,:3]-n),axis=1)<1e-4 if len(planes) else []
            opposite=np.max(np.abs(planes[:,:3]+n),axis=1)<1e-4 if len(planes) else []
            # Comparing d values alone amplifies normal roundoff at large
            # world coordinates. Test the actual wall vertices instead.
            matches=np.flatnonzero((same | opposite) &
                                   (np.max(np.abs(p@planes[:,:3].T-planes[:,3]),axis=0)<1e-4)) if len(planes) else []
            if hasattr(tree,'carved_plane_ids'):
                # Very thin cut fragments can acquire a noisy normal after
                # float32 welding. Their source is still one of the box's
                # exact planes; use vertex incidence to recover it.
                matches=[i for i in tree.carved_plane_ids
                         if np.max(np.abs(p@planes[i,:3]-planes[i,3]))<.003]
                if not matches:raise ValueError('Carved wall has no classifier plane')
            if len(matches):
                index=int(max(matches,key=lambda i:abs(np.dot(n,planes[i,:3]))))
                designator=signed(index | (LEAF if np.dot(n,planes[index,:3])<0 else 0))
            else:
                designator=len(tree.planes);tree.planes.append(np.r_[n,distance])
        ids=[]
        for point in p:
            key=tuple(np.asarray(point,dtype=np.float32))
            if key not in vertex_ids:
                vertex_ids[key]=len(vertices);vertices.append([*point,-1])
            vid=vertex_ids[key]
            if not ids or ids[-1]!=vid:ids.append(vid)
        if len(ids)>1 and ids[0]==ids[-1]:ids.pop()
        if len(set(ids))<3:raise ValueError('Collapsed collision polygon')
        ring=[]
        for a,b in zip(ids,ids[1:]+ids[:1]):
            reverse=edge_ids[b,a].pop() if edge_ids[b,a] else None
            if reverse is not None:
                eid=reverse;side=1;edges[eid][5]=sid
            else:
                eid=len(edges);side=0;edges.append([a,b,-1,-1,sid,-1]);edge_ids[a,b].append(eid)
            if vertices[a][3]<0:vertices[a][3]=eid
            ring.append((eid,side))
        for i,(eid,side) in enumerate(ring):edges[eid][2+side]=ring[(i+1)%len(ring)][0]
        surfaces.append([designator,ring[0][0],poly.flags,-1,poly.material])
        groups[designator].append((sid,p))
    validate_collision_rings(surfaces,edges,vertices)
    nodes2=[];refs=[]
    mappings=(((2,1),(1,2)),((0,2),(2,0)),((1,0),(0,1)))

    def partition(faces,depth=0):
        # A BSP2D has surface leaves only. There is no "outside" sentinel,
        # and its nodes must form a tree, not a shared fallback graph.
        if len(faces)==1:return leaf(faces[0][0])
        if depth>=120:raise ValueError('2D partition exceeds engine depth')
        candidates=[]
        bounds=np.array([[*p.min(axis=0),*p.max(axis=0)] for _,p in faces])
        for axis in (0,1):
            n=np.eye(2)[axis]
            candidates.append(np.r_[n,np.median((bounds[:,axis]+bounds[:,axis+2])/2)])
        for _,xy in faces[:32]:
            for a,b in zip(xy,np.roll(xy,-1,axis=0)):
                delta=b-a
                if np.linalg.norm(delta)>EPS:
                    n=unit([delta[1],-delta[0]])
                    candidates.append(np.r_[n,np.dot(n,a)])
        best=None
        for plane in candidates:
            ranges=[xy@plane[:2]-plane[2] for _,xy in faces]
            back=sum(float(d.min()) < -EPS for d in ranges)
            front=sum(float(d.max()) > EPS for d in ranges)
            if not back or not front or (back==len(faces) and front==len(faces)):continue
            score=(max(back,front),back+front)
            if best is None or score<best[0]:best=(score,plane,ranges)
        if best is None:
            # Coincident stock surfaces have the same spatial footprint. The
            # 3D tree owns air/solid membership; either surface is equivalent.
            return leaf(faces[0][0])
        _,plane,ranges=best
        halves=[[],[]]
        for (sid,xy),distance in zip(faces,ranges):
            if max(abs(distance))<=EPS:
                halves[0].append((sid,xy));halves[1].append((sid,xy))
            else:
                parts=split_polygon(Polygon(np.c_[xy,np.zeros(len(xy))],0),
                                    [*plane[:2],0.,plane[2]])
                for side,part in enumerate(parts):
                    if part is not None:halves[side].append((sid,part.vertices[:,:2]))
        # Clipping can discard a sub-epsilon sliver. Do not emit an empty
        # child: BSP2D leaves must always name an actual surface.
        if not halves[0]:return partition(halves[1],depth+1) if halves[1] else leaf(faces[0][0])
        if not halves[1]:return partition(halves[0],depth+1)
        index=len(nodes2);nodes2.append(None)
        left=partition(halves[0],depth+1);right=partition(halves[1],depth+1)
        nodes2[index]=[*plane,left,right]
        return index

    if hasattr(tree,'nodes'):
        per_leaf=defaultdict(lambda:defaultdict(list))
        for designator,faces in groups.items():
            for sid,points in faces:
                stack=[(0,Polygon(points,0))];leaves=set()
                while stack:
                    index,part=stack.pop()
                    if index<0:
                        if index!=-1:leaves.add(index&MASK)
                        continue
                    plane_id,back,front=tree.nodes[index];plane=tree.planes[plane_id]
                    distance=part.vertices@plane[:3]-plane[3]
                    if np.max(np.abs(distance))<=.003:
                        stack.extend(((back,part),(front,part)))
                    else:
                        for child,half in zip((back,front),split_polygon(part,plane)):
                            if half is not None:stack.append((child,half))
                for lid in leaves:per_leaf[lid][designator].append((sid,points))
        leaf_groups=[per_leaf[i] for i in range(tree.leaf_count)]
    else:
        leaf_groups=[groups]
    tree.collision_leaves=[]
    for group in leaf_groups:
        first=len(refs);two_sided=False
        for designator,faces in group.items():
            plane=tree.planes[designator&MASK]
            axis=int(np.argmax(np.abs(plane[:3])));sign=(plane[axis]>0) ^ bool(designator&LEAF)
            mapping=mappings[axis][int(sign)]
            projected=[(sid,p[:,mapping]) for sid,p in faces]
            refs.append([designator,partition(projected)])
            two_sided=two_sided or any(polygons[sid].flags&1 for sid,_ in faces)
        tree.collision_leaves.append([int(two_sided),len(refs)-first,first])
    return surfaces,edges,vertices,refs,nodes2


def validate_collision_rings(surfaces,edges,vertices):
    """Reject open cuts before serialization, with coordinates for diagnosis.

    The cache compiler requires both sides of every collision edge, including
    invisible surfaces. A T junction must split the neighbouring polygon too;
    accepting an unpaired edge would leave an invalid cache or a collision gap.
    """
    for eid,(a,b,forward,reverse,left,right) in enumerate(edges):
        if not (0<=a<len(vertices) and 0<=b<len(vertices)) or a==b:
            raise ValueError(f'Invalid collision edge {eid}: vertices {a}, {b}')
        if not (0<=left<len(surfaces) and 0<=right<len(surfaces)):
            raise ValueError(f'Open collision seam at edge {eid}: '
                             f'{vertices[a][:3]} -> {vertices[b][:3]} '
                             f'(surfaces {left}, {right}); split cut T junctions')
        if not (0<=forward<len(edges) and 0<=reverse<len(edges)):
            raise ValueError(f'Invalid collision edge links at {eid}')
    visits=set()
    for sid,surface in enumerate(surfaces):
        first=surface[1];eid=first;seen=set();last_vertex=None;first_vertex=None
        while eid not in seen:
            if not 0<=eid<len(edges):
                raise ValueError(f'Invalid collision ring for surface {sid}')
            seen.add(eid)
            a,b,forward,reverse,left,right=edges[eid]
            if left==sid:
                start,end,next_edge=a,b,forward
            elif right==sid:
                start,end,next_edge=b,a,reverse
            else:
                raise ValueError(f'Collision edge {eid} does not reference surface {sid}')
            if last_vertex is not None and start!=last_vertex:
                raise ValueError(f'Disconnected collision ring for surface {sid}')
            if first_vertex is None:first_vertex=start
            last_vertex=end;visits.add((eid,sid));eid=next_edge
        if eid!=first or last_vertex!=first_vertex or not 3<=len(seen)<=8:
            raise ValueError(f'Broken collision ring for surface {sid}: {len(seen)} edges, '
                             f'end edge {eid}, first {first}, vertices {last_vertex}/{first_vertex}')
    expected={(eid,sid) for eid,e in enumerate(edges) for sid in e[4:6]}
    if visits!=expected:
        raise ValueError('Collision edges contain unreachable surface sides')


def fill_bsp(blood,donor,render,collision,boxes,survey):
    shader_classes={m.shader.filepath:m.shader.tag_class.enum_name
                    for source in (blood,donor) for lm in source.data.tagdata.lightmaps.STEPTREE
                    for m in lm.materials.STEPTREE}
    shader_classes[r'levels\test\beavercreek\shaders\beavercreek ladder']='shader_environment'
    tree=AirTree(blood,donor,np.array(survey['rotation']),np.array(survey['translation']))
    for box in boxes:tree.carve(box)
    status=tree.check()
    surfaces,edges,vertices,refs,nodes2=collision_arrays(tree,collision)
    bsp=blood.data.tagdata;c=bsp.collision_bsp.STEPTREE[0]
    set_rows(c.bsp3d_nodes,tree.nodes);set_rows(c.planes,tree.planes)
    set_rows(c.leaves,tree.collision_leaves)
    set_rows(c.bsp2d_references,refs);set_rows(c.bsp2d_nodes,nodes2)
    # BoolBlock fields need value assignment, rather than replacing their nodes.
    del c.surfaces.STEPTREE[:]
    for p,e,flags,br,material in surfaces:
        c.surfaces.STEPTREE.append();s=c.surfaces.STEPTREE[-1]
        s.plane=p;s.first_edge=e;s.flags.data=flags;s.breakable_surface=br;s.material=material
    set_rows(c.edges,edges);set_rows(c.vertices,vertices)
    for material in donor.data.tagdata.collision_materials.STEPTREE:
        bsp.collision_materials.STEPTREE.append(copy.deepcopy(material))
    by_shader=defaultdict(list)
    for poly in render:by_shader[poly.material].append(poly)
    # Surface indices below are assigned in material order. Visibility bounds
    # must describe that same order, including triangles added by carving.
    render=[poly for polys in by_shader.values() for poly in polys]
    del bsp.surfaces.STEPTREE[:];del bsp.lightmaps.STEPTREE[:]
    bsp.lightmaps.STEPTREE.append();lm=bsp.lightmaps.STEPTREE[0];lm.bitmap_index=-1
    groups=[]
    for shader,polys in by_shader.items():
        lm.materials.STEPTREE.append();m=lm.materials.STEPTREE[-1]
        m.shader.tag_class.set_to(shader_classes[shader]);m.shader.filepath=shader
        m.breakable_surface=-1;m.ambient_color[:]=[.65,.65,.65]
        m.surfaces=len(bsp.surfaces.STEPTREE);m.surface_count=len(polys)
        data=bytearray();count=0
        for poly in polys:
            face_normal=polygon_normal(poly.vertices)
            for point in poly.vertices:
                point=point.copy()
                point[3:6]=unit(point[3:6]) if np.linalg.norm(point[3:6])>EPS else face_normal
                tangent=point[9:12]-point[3:6]*np.dot(point[9:12],point[3:6])
                if np.linalg.norm(tangent)<=EPS:
                    basis=np.eye(3)[np.argmin(np.abs(point[3:6]))]
                    tangent=np.cross(basis,point[3:6])
                point[9:12]=unit(tangent)
                point[6:9]=unit(np.cross(point[3:6],point[9:12]))
                data.extend(struct.pack('<14f',*point))
            bsp.surfaces.STEPTREE.append();bsp.surfaces.STEPTREE[-1][:]=[count,count+1,count+2];count+=3
        if count>65535:raise ValueError('Material exceeds 16-bit vertex indices')
        # This traversal prototype has no baked lightmap bitmap. The engine
        # requires zero lightmap vertices in that case, not placeholder data.
        m.vertices_count=count;m.lightmap_vertices_count=0
        m.uncompressed_vertices.data=bytes(data)
        m.compressed_vertices.data=b''
        groups.extend([0,len(lm.materials.STEPTREE)-1,len(polys),*range(m.surfaces,m.surfaces+len(polys))])
    bsp.lightmap_bitmaps.filepath='';bsp.lightmap_bitmaps.tag_class.set_to('bitmap')
    points=np.concatenate([p.vertices[:,:3] for p in render])
    low=points.min(axis=0);high=points.max(axis=0)
    bsp.vehicle_floor=float(low[2]-2);bsp.vehicle_ceiling=float(high[2]+5)
    for axis,name in enumerate(('world_bounds_x','world_bounds_y','world_bounds_z')):bsp[name][:]=[low[axis]-.01,high[axis]+.01]
    # Node/leaf bounds are relative byte rectangles: full-parent bounds are
    # conservative while qualification is focused on geometry and collision.
    del bsp.nodes.STEPTREE[:]
    for _ in tree.nodes:bsp.nodes.STEPTREE.append();bsp.nodes.STEPTREE[-1].unknown=bytes([0,255]*3)
    del bsp.leaves.STEPTREE[:]
    for _ in range(tree.leaf_count):
        bsp.leaves.STEPTREE.append();l=bsp.leaves.STEPTREE[-1]
        l.unknown0=l.unknown1=l.unknown2=-256;l.unknown3=0;l.cluster=0
        l.surface_references=0;l.surface_reference_count=len(render)
    set_rows(bsp.leaf_surfaces,[[i,0] for i in range(len(render))])
    del bsp.clusters.STEPTREE[:];bsp.clusters.STEPTREE.append();cluster=bsp.clusters.STEPTREE[0]
    for name in ('fog','background_sound','sound_environment','weather'):setattr(cluster,name,-1)
    cluster.transition_structure_bsp=65535
    cluster.sky=0;set_rows(cluster.surface_indices,[[x] for x in groups])
    # The native engine accepts at most 128 surfaces per subcluster.
    for first in range(0,len(render),128):
        indices=range(first,min(first+128,len(render)))
        bounds=np.concatenate([render[i].vertices[:,:3] for i in indices])
        cluster.subclusters.STEPTREE.append();sub=cluster.subclusters.STEPTREE[-1]
        for axis,name in enumerate(('world_bounds_x','world_bounds_y','world_bounds_z')):
            sub[name][:]=[bounds[:,axis].min()-.01,bounds[:,axis].max()+.01]
        set_rows(sub.surface_indices,[[i] for i in indices])
    bsp.cluster_data.data=struct.pack('<I',1);bsp.sound_pas_data.data=b''
    for name in ('cluster_portals','lens_flares','lens_flare_markers','breakable_surfaces','fog_planes','fog_regions','fog_palettes',
                 'weather_palettes','weather_polyhedras','markers','detail_objects','runtime_decals','leaf_map_leaves','leaf_map_portals'):
        del bsp[name].STEPTREE[:]
    walk=[]
    for plane,*_ in surfaces:
        normal=tree.planes[plane&MASK][:3]*(-1 if plane&LEAF else 1)
        walk.append([64 if normal[2]>.7 else 0])
    set_rows(bsp.pathfinding_surfaces,walk);del bsp.pathfinding_edges.STEPTREE[:]
    status.update(render_triangles=len(render),collision_surfaces=len(surfaces),collision_edges=len(edges),
                  collision_vertices=len(vertices),planes=len(tree.planes),plane_references=len(refs),bsp2d_nodes=len(nodes2))
    return tree,status
