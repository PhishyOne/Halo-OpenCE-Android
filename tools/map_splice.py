"""Offline, private-asset geometry operations for the Blood Gulch splice.

Inputs are HEK tags supplied separately. No retail geometry belongs in git.
Coordinates and all tolerances here use Halo world units (one unit = 3.048 m).
"""
from dataclasses import dataclass
from pathlib import Path
import math
import struct

import numpy as np

EPS = 1e-6
VERTEX = struct.Struct('<14f')


def unit(v):
    v = np.asarray(v, dtype=float)
    length = np.linalg.norm(v)
    if length < EPS:
        raise ValueError('Degenerate direction')
    return v / length


def polygon_normal(points):
    points=np.asarray(points)[:,:3]
    points=points-points[0]
    area=sum((np.cross(a,b) for a,b in zip(points,np.roll(points,-1,axis=0))),np.zeros(3))
    length=np.linalg.norm(area)
    if length<=EPS**2:raise ValueError('Degenerate polygon')
    return area/length


@dataclass
class Polygon:
    vertices: np.ndarray
    material: object
    flags: int = 0
    plane: int = -1

    def __post_init__(self):
        self.vertices = np.asarray(self.vertices, dtype=float)
        if self.vertices.ndim != 2 or self.vertices.shape[1] < 3:
            raise ValueError('Expected vertex rows beginning with XYZ')
        if not np.isfinite(self.vertices).all():
            raise ValueError('Non-finite geometry')

    def with_vertices(self, vertices):
        return Polygon(vertices, self.material, self.flags, self.plane)


def split_polygon(poly, plane, epsilon=EPS):
    """Split on n.xyz - d. Preserve/interpolate the complete vertex record."""
    vertices = poly.vertices
    distances = vertices[:, :3] @ np.asarray(plane[:3]) - plane[3]
    if np.max(distances) <= epsilon:
        return poly, None
    if np.min(distances) >= -epsilon:
        return None, poly
    sides = [[], []]
    for i, a in enumerate(vertices):
        b = vertices[(i + 1) % len(vertices)]
        da, db = distances[i], distances[(i + 1) % len(vertices)]
        if da <= epsilon:
            sides[0].append(a)
        if da >= -epsilon:
            sides[1].append(a)
        if (da < -epsilon and db > epsilon) or (da > epsilon and db < -epsilon):
            crossing = a + (b - a) * (da / (da - db))
            sides[0].append(crossing)
            sides[1].append(crossing)
    def result(points):
        if len(points) < 3:
            return None
        clean = [p for i, p in enumerate(points)
                 if np.linalg.norm(p[:3] - points[i-1][:3]) > epsilon]
        if len(clean) < 3:
            return None
        area = sum(np.linalg.norm(np.cross(clean[i][:3]-clean[0][:3],
                                          clean[i+1][:3]-clean[0][:3]))
                   for i in range(1, len(clean)-1))
        return poly.with_vertices(clean) if area > epsilon**2 else None
    return result(sides[0]), result(sides[1])


@dataclass
class Box:
    name: str
    center: np.ndarray
    axes: np.ndarray
    half: np.ndarray
    ladder_face: int = -1

    def __post_init__(self):
        self.center = np.asarray(self.center, dtype=float)
        self.axes = np.asarray(self.axes, dtype=float)
        self.half = np.asarray(self.half, dtype=float)
        if self.axes.shape != (3, 3) or not np.allclose(self.axes @ self.axes.T, np.eye(3)):
            raise ValueError('Box axes must be orthonormal')
        if (self.half <= 0).any():
            raise ValueError('Box dimensions must be positive')

    @property
    def planes(self):
        return [np.r_[sign * axis, np.dot(sign * axis, self.center) + h]
                for axis, h in zip(self.axes, self.half) for sign in (-1, 1)]

    @property
    def corners(self):
        return np.array([self.center + np.array((x, y, z)) @ self.axes
                         for x in (-self.half[0], self.half[0])
                         for y in (-self.half[1], self.half[1])
                         for z in (-self.half[2], self.half[2])])

    def contains(self, point, margin=0):
        return bool(np.all(np.abs(self.axes @ (np.asarray(point)-self.center)) <= self.half-margin))

    def polygons(self, material):
        """Walls face the new air volume; physical ladder faces use bit 2."""
        for index, plane in enumerate(self.planes):
            axis = index // 2
            a, b = self.axes[(axis+1) % 3], self.axes[(axis+2) % 3]
            ha, hb = self.half[(axis+1) % 3], self.half[(axis+2) % 3]
            middle = self.center + (-1 if index % 2 == 0 else 1)*self.axes[axis]*self.half[axis]
            points = [middle + sa*a*ha + sb*b*hb for sa, sb in ((-1,-1),(1,-1),(1,1),(-1,1))]
            if np.dot(np.cross(points[1]-points[0], points[2]-points[0]), -plane[:3]) < 0:
                points.reverse()
            yield Polygon(points, material, 4 if index == self.ladder_face else 0)


def subtract_box(poly, box):
    """Keep only outside fragments. In particular, a floor gets a real hole."""
    if any(np.min(poly.vertices[:,:3]@p[:3]-p[3])>EPS for p in box.planes):
        return [poly]
    inside = poly
    outside = []
    for plane in box.planes:
        if inside is None:
            break
        inside, fragment = split_polygon(inside, plane)
        if fragment is not None:
            outside.append(fragment)
    return outside


def subtract_boxes(polygons, boxes):
    out = list(polygons)
    for box in boxes:
        out = [part for poly in out for part in subtract_box(poly, box)]
    return out


def weld_collision_vertices(polygons,tolerance=.002):
    """Join cut endpoints within 6.096 mm in world space.

    Oblique cuts can reach a shared point through different clipping orders.
    Canonicalize those endpoints before finding T junctions; do not round the
    whole world to a coarse grid or merge separate edge rings.
    """
    from scipy.spatial import cKDTree
    points=np.unique(np.asarray(np.concatenate([p.vertices for p in polygons]),dtype=np.float32),axis=0)
    parent=np.arange(len(points))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return int(i)
    for a,b in sorted(cKDTree(points).query_pairs(tolerance)):
        a,b=root(a),root(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    ids={tuple(p):root(i) for i,p in enumerate(points)}
    out=[]
    for p in polygons:
        vertices=[points[ids[tuple(x)]] for x in np.asarray(p.vertices,dtype=np.float32)]
        vertices=[a for a,b in zip(vertices,vertices[-1:]+vertices[:-1]) if not np.array_equal(a,b)]
        seen=set();vertices=[x for x in vertices if not (tuple(x) in seen or seen.add(tuple(x)))]
        if len(vertices)>=3:
            try:polygon_normal(vertices)
            except ValueError:continue  # zero-area fragment after endpoint welding
            out.append(p.with_vertices(vertices))
    return out


def split_t_junctions(polygons,tolerance=.002):
    """Weld new cut edges into their neighbours before rebuilding edge rings."""
    from scipy.spatial import cKDTree
    polygons=weld_collision_vertices(polygons)
    points=np.unique(np.concatenate([p.vertices[:,:3] for p in polygons]),axis=0)
    spatial=cKDTree(points)
    result=[]
    for p in polygons:
        ring=[]
        for a,b in zip(p.vertices,np.roll(p.vertices,-1,axis=0)):
            delta=b-a;length2=np.dot(delta,delta)
            if length2<=EPS**2:continue
            ids=spatial.query_ball_point((a+b)/2,math.sqrt(length2)/2+tolerance)
            candidates=points[ids];t=(candidates-a)@delta/length2
            distance=np.linalg.norm(candidates-(a+t[:,None]*delta),axis=1)
            select=(t>0)&(t<1)&(distance<=tolerance)&(np.linalg.norm(candidates-a,axis=1)>tolerance)&(np.linalg.norm(candidates-b,axis=1)>tolerance)
            ring.append(a)
            ring.extend(candidates[select][np.argsort(t[select])])
        result.append(p.with_vertices(ring))
    return result


def limit_collision_edges(polygons,maximum=8):
    """Subdivide long rings without dropping their welded boundary vertices."""
    out=[]
    for p in polygons:
        # The tag stores float32 coordinates. Cut intersections that differ
        # only below that precision must be one endpoint before subdivision.
        points=np.asarray(p.vertices,dtype=np.float32).astype(float)
        points=np.array([a for a,b in zip(points,np.roll(points,1,axis=0))
                         if not np.array_equal(a,b)])
        seen=set();points=np.array([x for x in points if not (tuple(x) in seen or seen.add(tuple(x)))])
        if len(points)<3:continue
        try:polygon_normal(points)
        except ValueError:continue
        p=p.with_vertices(points)
        if len(p.vertices)<=maximum:
            out.append(p)
            continue
        center=p.vertices.mean(axis=0)
        for a,b in zip(p.vertices,np.roll(p.vertices,-1,axis=0)):
            vertices=np.asarray([center,a,b],dtype=np.float32)
            try:polygon_normal(vertices)
            except ValueError:continue
            out.append(p.with_vertices(vertices))
    return out


def discard_isolated_cut_slivers(polygons,tolerance=.002):
    """Remove isolated, sub-weld-width clipping debris, never an open boundary.

    A face is removed only when all its directed edges are surplus to the
    reverse-edge counts. Connected shell boundaries remain subject to the
    closed ring validator, including coincident stock edge rings.
    """
    edges={}
    for i,p in enumerate(polygons):
        for a,b in zip(p.vertices,np.roll(p.vertices,-1,axis=0)):
            edges.setdefault((tuple(a),tuple(b)),set()).add(i)
    result=[]
    for i,p in enumerate(polygons):
        if any(len(edges.get((tuple(a),tuple(b)),set())) <=
               len(edges.get((tuple(b),tuple(a)),set()))
               for a,b in zip(p.vertices,np.roll(p.vertices,-1,axis=0))):
            result.append(p);continue
        q=p.vertices-p.vertices[0]
        area=np.linalg.norm(sum((np.cross(a,b) for a,b in zip(q,np.roll(q,-1,axis=0))),np.zeros(3)))
        longest=max(np.linalg.norm(a-b) for a in p.vertices for b in p.vertices)
        if area/max(longest,EPS)>tolerance:result.append(p)
    return result


def read_bsp(path):
    from reclaimer.hek.defs.sbsp import sbsp_def
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError('Missing or oversized BSP tag')
    tag = sbsp_def.build(filepath=path)
    if len(tag.data.tagdata.collision_bsp.STEPTREE) != 1:
        raise ValueError('Expected one collision BSP')
    return tag


def render_polygons(tag):
    bsp = tag.data.tagdata
    for lightmap in bsp.lightmaps.STEPTREE:
        for material in lightmap.materials.STEPTREE:
            count = material.vertices_count
            raw = material.uncompressed_vertices.data
            if count < 0 or count * VERTEX.size > len(raw):
                raise ValueError('Invalid uncompressed vertex buffer')
            vertices = np.array(list(VERTEX.iter_unpack(raw[:count*VERTEX.size])))
            start, end = material.surfaces, material.surfaces+material.surface_count
            if start < 0 or end > len(bsp.surfaces.STEPTREE):
                raise ValueError('Invalid material surface range')
            for face in bsp.surfaces.STEPTREE[start:end]:
                ids = list(face)
                if max(ids) >= count:
                    raise ValueError('Invalid triangle index')
                yield Polygon(vertices[ids], material.shader.filepath)


def collision_polygons(tag):
    collision = tag.data.tagdata.collision_bsp.STEPTREE[0]
    edges, vertices = collision.edges.STEPTREE, collision.vertices.STEPTREE
    for sid, surface in enumerate(collision.surfaces.STEPTREE):
        first = surface.first_edge
        eid, points, seen = first, [], set()
        while eid not in seen:
            if eid < 0 or eid >= len(edges):
                raise ValueError('Invalid collision edge index')
            seen.add(eid)
            edge = edges[eid]
            if edge.left_surface == sid:
                vid, eid = edge.start_vertex, edge.forward_edge
            elif edge.right_surface == sid:
                vid, eid = edge.end_vertex, edge.reverse_edge
            else:
                raise ValueError('Collision edge does not belong to surface')
            if vid < 0 or vid >= len(vertices):
                raise ValueError('Invalid collision vertex index')
            points.append(list(vertices[vid])[:3])
            if len(points) > 128:
                raise ValueError('Collision ring exceeds safe limit')
        if eid != first or len(points) < 3:
            raise ValueError('Broken collision surface ring')
        yield Polygon(points, surface.material, surface.flags.data, surface.plane)


def transform(polygons, rotation, translation):
    rotation, translation = np.asarray(rotation), np.asarray(translation)
    for p in polygons:
        vertices = p.vertices.copy()
        vertices[:, :3] = vertices[:, :3] @ rotation.T + translation
        if vertices.shape[1] == 14:
            for offset in (3, 6, 9):
                vertices[:, offset:offset+3] = vertices[:, offset:offset+3] @ rotation.T
        yield p.with_vertices(vertices)


def point_leaf(tag, point):
    c = tag.data.tagdata.collision_bsp.STEPTREE[0]
    index, seen = 0, set()
    while index >= 0:
        if index >= len(c.bsp3d_nodes.STEPTREE) or index in seen:
            raise ValueError('Invalid BSP node traversal')
        seen.add(index)
        node = c.bsp3d_nodes.STEPTREE[index]
        plane = c.planes.STEPTREE[node.plane]
        distance = np.dot(list(plane)[:3], point)-plane.d
        index = node.front_child if distance >= 0 else node.back_child
    return index


def keep_solid_fragments(poly, tag, rotation=None, translation=None):
    """Clip against the original point-space BSP; retain only solid portions."""
    c = tag.data.tagdata.collision_bsp.STEPTREE[0]
    rotation = np.eye(3) if rotation is None else np.asarray(rotation)
    translation = np.zeros(3) if translation is None else np.asarray(translation)
    stack = [(0, poly, 0)]
    out = []
    while stack:
        index, fragment, depth = stack.pop()
        if index < 0:
            if index == -1:
                out.append(fragment)
            continue
        if depth > 128 or index >= len(c.bsp3d_nodes.STEPTREE):
            raise ValueError('Invalid BSP during polygon clipping')
        node = c.bsp3d_nodes.STEPTREE[index]
        original = c.planes.STEPTREE[node.plane]
        normal = rotation @ np.array(list(original)[:3])
        plane = np.r_[normal, original.d+np.dot(normal, translation)]
        behind, front = split_polygon(fragment, plane)
        if behind is not None:
            stack.append((node.back_child, behind, depth+1))
        if front is not None:
            stack.append((node.front_child, front, depth+1))
    return out


def triangulate(polygons):
    for p in polygons:
        for i in range(1, len(p.vertices)-1):
            a,b,c=p.vertices[[0,i,i+1],:3]
            if np.linalg.norm(np.cross(b-a,c-a))>EPS**2:
                yield p.with_vertices(p.vertices[[0, i, i+1]])


def ray_floor(polygons, x, y, top=1):
    """Highest upward-facing triangle below top at an exact XY."""
    heights = []
    for p in triangulate(polygons):
        a, b, c = p.vertices[:, :3]
        normal = np.cross(b-a, c-a)
        if normal[2] <= EPS:
            continue
        matrix = np.array([[b[0]-a[0], c[0]-a[0]], [b[1]-a[1], c[1]-a[1]]])
        if abs(np.linalg.det(matrix)) < EPS:
            continue
        u, v = np.linalg.solve(matrix, [x-a[0], y-a[1]])
        if u >= -EPS and v >= -EPS and u+v <= 1+EPS:
            z = a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
            if z < top:
                heights.append(z)
    return max(heights) if heights else None
