"""Render export regressions with synthetic, asset-free BSP tags."""
import sys
from pathlib import Path
import numpy as np
import pytest

pytest.importorskip('reclaimer')
sys.path.insert(0,str(Path(__file__).parent))
from reclaimer.hek.defs.sbsp import sbsp_def
from map_splice import Polygon,Box,polygon_normal
from bloodgulch_basement import wall_render
from splice_bsp import fill_bsp,set_rows,leaf
from bsp_render_check import check


def exported_fixture():
    sources=[]
    for shader in ('near','far'):
        tag=sbsp_def.build();bsp=tag.data.tagdata
        bsp.collision_bsp.STEPTREE.append();collision=bsp.collision_bsp.STEPTREE[0]
        set_rows(collision.planes,[[0,0,1,0]])
        set_rows(collision.bsp3d_nodes,[[0,-1,leaf(0)]])
        set_rows(collision.leaves,[[0,0,0]])
        bsp.lightmaps.STEPTREE.append()
        materials=bsp.lightmaps.STEPTREE[0].materials.STEPTREE;materials.append()
        materials[-1].shader.filepath=shader
        materials[-1].shader.tag_class.set_to('shader_environment')
        sources.append(tag)
    render=[]
    for i in range(260):
        vertices=np.zeros((3,14))
        vertices[:,:3]=np.array([[0,0,0],[0,1,0],[1,0,0]])+[100*(i%2),i//2,0]
        vertices[:,5]=1;vertices[:,9]=1
        render.append(Polygon(vertices,'near' if i%2==0 else 'far'))
    fill_bsp(*sources,render,[],[],{'rotation':np.eye(3).tolist(),'translation':[0,0,-2]})
    return sources[0]


def test_visibility_bounds_follow_exported_material_order():
    # Interleaved source textures become two contiguous material buffers.
    # The first 128 exported triangles reach Y=128, unlike the first 128
    # input triangles, which only reach Y=64. The old exporter fails here.
    tag=exported_fixture()
    assert check(tag)==dict(render_triangles=260,subclusters=3,covered_surfaces=260)


def test_render_check_rejects_stale_bounds_and_missing_surfaces():
    tag=exported_fixture();cluster=tag.data.tagdata.clusters.STEPTREE[0]
    sub=cluster.subclusters.STEPTREE[0];original=sub.world_bounds_y[1]
    sub.world_bounds_y[1]=64.01
    with pytest.raises(ValueError,match='outside subcluster'):check(tag)
    sub.world_bounds_y[1]=original
    del cluster.subclusters.STEPTREE[-1]
    with pytest.raises(ValueError,match='missing from visibility'):check(tag)


def test_carved_walls_floors_and_ceilings_render_toward_the_air():
    box=Box('room',[0,0,0],np.eye(3),[2,3,1],ladder_face=0)
    for collision in box.polygons(0):
        render=wall_render(collision,'wall')
        # Air-facing collision and lighting normals agree, while render
        # winding follows the engine's clockwise front-face convention.
        expected=polygon_normal(collision.vertices)
        assert np.allclose(render.vertices[:,3:6],expected)
        assert np.dot(polygon_normal(render.vertices),expected)<-.999
        assert np.dot(expected,-render.vertices[0,:3])>0


def test_render_check_rejects_a_backwards_front_face():
    tag=exported_fixture();face=tag.data.tagdata.surfaces.STEPTREE[0]
    face[1],face[2]=face[2],face[1]
    with pytest.raises(ValueError,match='faces away'):check(tag)
