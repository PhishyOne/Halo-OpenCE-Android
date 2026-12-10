"""Geometry regressions; no retail tags are embedded in these tests."""
import sys
import collections
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip('reclaimer')
sys.path.insert(0,str(Path(__file__).parent))
from map_splice import Box,Polygon,subtract_box,subtract_boxes,split_t_junctions,polygon_normal,ray_floor,limit_collision_edges,unit
from splice_bsp import collision_arrays,AirTree,leaf


def box(center=(0,0,0),half=(1,1,1)):
    return Box('fixture',np.array(center),np.eye(3),np.array(half))


def area(polygons):
    return sum(sum(np.linalg.norm(np.cross(p.vertices[i]-p.vertices[0],p.vertices[i+1]-p.vertices[0]))/2
                   for i in range(1,len(p.vertices)-1)) for p in polygons)


def test_floor_is_open_only_inside_shaft():
    floor=Polygon([[-2,-2,0],[2,-2,0],[2,2,0],[-2,2,0]],'floor')
    cut=subtract_box(floor,box())
    assert area(cut)==pytest.approx(12)
    assert ray_floor(cut,0,0) is None
    for xy in [(1.1,0),(-1.1,0),(0,1.1),(0,-1.1)]:assert ray_floor(cut,*xy)==0
    assert ray_floor([floor],0,0)==0  # unchanged source is a blocking control


def test_unrelated_ceiling_is_not_split():
    ceiling=Polygon([[-2,-2,50],[2,-2,50],[2,2,50],[-2,2,50]],'ceiling')
    result=subtract_box(ceiling,box())
    assert len(result)==1 and result[0] is ceiling


def test_coincident_edge_pairs_are_not_lost():
    # Retail BSPs can have coincident rings with separate topology. A single
    # dictionary value per edge loses earlier unmatched edges.
    polygons=[*box().polygons(0),*box().polygons(0)]
    tree=SimpleNamespace(planes=[])
    _,edges,_,_,_=collision_arrays(tree,polygons)
    assert len(edges)==24
    assert all(left>=0 and right>=0 for *_,left,right in edges)


def test_t_junction_splits_both_ends_consistently():
    a=Polygon([[0,0,0],[2,0,0],[2,1,0],[0,1,0]],0)
    b=Polygon([[1,0,0],[0,0,0],[0,-1,0],[1,-1,0]],0)
    result=split_t_junctions([a,b])
    assert any(np.array_equal(p,[1,0,0]) for p in result[0].vertices)
    assert area(result)==pytest.approx(3)


def test_closed_collision_with_t_junction_requires_neighbour_split():
    faces=list(box().polygons(0))
    # One face is subdivided. Its neighbours still have the original long
    # edges, reproducing a floor cut meeting a shaft wall.
    from map_splice import split_polygon
    halves=split_polygon(faces[0],[0,1,0,0])
    cut=[*halves,*faces[1:]]
    with pytest.raises(ValueError,match='Open collision seam'):
        collision_arrays(SimpleNamespace(planes=[]),cut)
    repaired=split_t_junctions(cut)
    _,edges,_,_,_=collision_arrays(SimpleNamespace(planes=[]),repaired)
    assert all(left>=0 and right>=0 for *_,left,right in edges)
    assert area(repaired)==pytest.approx(area(faces))


def test_missing_wall_is_rejected_instead_of_disabling_collision_checks():
    with pytest.raises(ValueError,match='Open collision seam'):
        collision_arrays(SimpleNamespace(planes=[]),list(box().polygons(0))[1:])


def test_carved_walls_reference_the_actual_classifier_planes():
    volume=box()
    tree=SimpleNamespace(planes=volume.planes)
    surfaces,_,_,_,_=collision_arrays(tree,list(volume.polygons(0)))
    assert len(tree.planes)==6
    assert [s[0]&0x7fffffff for s in surfaces]==list(range(6))
    assert all(s[0]&0x80000000 for s in surfaces)  # walls face inward


def test_parallel_shafts_share_their_identical_boundary_planes():
    tree=AirTree.__new__(AirTree)
    tree.planes=[np.array([0.,0.,1.,0.])]
    tree.nodes=[[0,-1,leaf(0)]];tree.leaf_count=1;tree.carved_plane_ids=set()
    tree.carve(box(center=(0,0,-1),half=(1,1,2)))
    tree.carve(box(center=(10,0,-1),half=(1,1,2)))
    # Four X planes, two Y planes, two Z planes, plus the input plane.
    assert len(tree.planes)==9
    assert len(tree.carved_plane_ids)==8
    assert tree.check()['reachable_nodes']==len(tree.nodes)


def test_subdivision_keeps_cut_vertices_below_the_eight_edge_limit():
    faces=list(box().polygons(0));p=faces[0]
    ring=[]
    for a,b in zip(p.vertices,np.roll(p.vertices,-1,axis=0)):
        ring.extend([a,a+(b-a)/3,a+2*(b-a)/3])
    faces[0]=p.with_vertices(ring)
    repaired=limit_collision_edges(split_t_junctions(faces))
    assert max(len(p.vertices) for p in repaired)<=8
    collision_arrays(SimpleNamespace(planes=[]),repaired)
    assert area(repaired)==pytest.approx(area(faces))


def test_submillimeter_endpoint_noise_is_welded_but_separate_geometry_stays_apart():
    faces=list(box().polygons(0));vertices=faces[0].vertices.copy()
    vertices[0,1]+=8e-5;faces[0]=faces[0].with_vertices(vertices)
    with pytest.raises(ValueError,match='Open collision seam'):
        collision_arrays(SimpleNamespace(planes=[]),faces)
    repaired=limit_collision_edges(split_t_junctions(faces))
    collision_arrays(SimpleNamespace(planes=[]),repaired)
    separate=[*box().polygons(0),*box(center=(2.01,0,0)).polygons(0)]
    _,_,vertices,_,_=collision_arrays(SimpleNamespace(planes=[]),limit_collision_edges(split_t_junctions(separate)))
    assert len(vertices)==16  # retain the 30.48 mm gap


def test_ramp_ends_on_room_floor_without_a_nonwalkable_step():
    room=box(center=(0,0,1),half=(2,2,1))
    start=np.array([-12.,0.,2.]);end=np.array([-2.,0.,0.])
    forward=unit(end-start);side=np.array([0.,1.,0.]);up=unit(np.cross(forward,side))
    ramp=Box('ramp',(start+end)/2-forward*.225+up*.6,np.array([forward,side,up]),
             np.array([np.linalg.norm(end-start)/2+.225,.65,.6]))
    faces=[p for a,b in ((room,ramp),(ramp,room)) for p in subtract_boxes(a.polygons(0),[b])]
    faces=limit_collision_edges(split_t_junctions(faces))
    _,edges,_,_,_=collision_arrays(SimpleNamespace(planes=[]),faces)
    walk={i for i,p in enumerate(faces) if polygon_normal(p.vertices)[2]>.7}
    neighbours={i:set() for i in walk}
    for *_,a,b in edges:
        if a in walk and b in walk:neighbours[a].add(b);neighbours[b].add(a)
    seen=set();todo=[next(iter(walk))]
    while todo:
        i=todo.pop()
        if i not in seen:seen.add(i);todo.extend(neighbours[i]-seen)
    assert seen==walk


def test_normal_tolerates_collinear_first_three_vertices():
    points=[[0,0,0],[1,0,0],[2,0,0],[2,1,0],[0,1,0]]
    assert polygon_normal(points)==pytest.approx([0,0,1])


def test_cut_interpolates_original_texture_coordinates():
    p=Polygon([[-2,-2,0,0,0],[2,-2,0,4,0],[2,2,0,4,4],[-2,2,0,0,4]],'material')
    for part in subtract_box(p,box()):
        assert part.material=='material'
        assert part.vertices[:,3:]==pytest.approx(part.vertices[:,:2]+2)


def test_isolated_cut_debris_does_not_hide_real_open_edges():
    from map_splice import discard_isolated_cut_slivers
    shell=list(box().polygons(0))
    debris=Polygon([[5,0,0],[6,0,0],[5,.0001,0]],0)
    result=discard_isolated_cut_slivers(shell+[debris])
    assert len(result)==len(shell)
    collision_arrays(SimpleNamespace(planes=[]),result)
    # A substantial open face remains for the ring checker to reject.
    bad=discard_isolated_cut_slivers(shell+[Polygon([[5,0,0],[6,0,0],[5,1,0]],0)])
    with pytest.raises(ValueError,match='Open collision seam'):
        collision_arrays(SimpleNamespace(planes=[]),bad)


def test_close_parallel_classifier_planes_keep_distinct_identities():
    from splice_bsp import signed,LEAF
    registry=SimpleNamespace(planes=[],carved_plane_ids=set())
    a=box(center=(0,0,1),half=(1,1,1))
    b=box(center=(0,0,1.0001),half=(1,1,1))
    first=AirTree.register_box_planes(registry,a)
    second=AirTree.register_box_planes(registry,b)
    assert first[4]!=second[4]
    faces=list(a.polygons(0))
    for face,pid in zip(faces,first):face.plane=signed(pid|LEAF)
    surfaces,*_=collision_arrays(registry,faces)
    assert [x[0] for x in surfaces]==[signed(i|LEAF) for i in first]


def test_sloped_entrance_and_level_landing_share_walkable_edges():
    room=Box('room',np.array([0.,0.,1.]),np.eye(3),np.array([2.,2.,1.]))
    start=np.array([-12.,0.,2.]);end=np.array([-2.45,0.,-.0001]);forward=unit(end-start);side=np.array([0.,1.,0.]);up=unit(np.cross(forward,side))
    ramp=Box('ramp',(start+end)/2-forward*.225+up*.6,np.array([forward,side,up]),np.array([np.linalg.norm(end-start)/2+.225,.4,.6]))
    landing=Box('landing',end+[.5975,0,.5999],np.eye(3),np.array([.6025,.42,.6]))
    boxes=[room,ramp,landing];faces=[]
    for i,b in enumerate(boxes):faces.extend(subtract_boxes(b.polygons(0),boxes[:i]+boxes[i+1:]))
    from map_splice import discard_isolated_cut_slivers
    faces=discard_isolated_cut_slivers(limit_collision_edges(split_t_junctions(faces)))
    _,edges,_,_,_=collision_arrays(SimpleNamespace(planes=[]),faces)
    walk={i for i,p in enumerate(faces) if polygon_normal(p.vertices)[2]>.7};adj=collections.defaultdict(set)
    for *_,a,b in edges:
     if a in walk and b in walk:adj[a].add(b);adj[b].add(a)
    seen=set();todo=[next(iter(walk))]
    while todo:
     i=todo.pop()
     if i not in seen:seen.add(i);todo.extend(adj[i]-seen)
    assert seen==walk
