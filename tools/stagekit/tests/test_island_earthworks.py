"""The real fixture biped walks through buried rooms, stairs and pillbox doors."""
import math
import struct
import pytest
import runner

ROUTES = [('depot_west_east',(-2638,-978,0),0,24,0,-2562),
          ('depot_north',(-2600,-974,-4),math.pi/2,13,1,-944)]
for name,x,y in [('hayfield',-2600,-920),('east_field',2850,1000)]:
    for dx in (-56,42):
        ROUTES.append((f'{name}_{dx}',(x+dx+5,y+24,-1.65),math.pi/2,12,1,y+46))

@pytest.mark.parametrize('name,start,yaw,seconds,axis,goal',ROUTES)
def test_standing_walks_earthwork_exits(stagekit,tmp_path,name,start,yaw,seconds,axis,goal):
    path=runner.generate(stagekit,'royale_crossroads',tmp_path)
    data=bytearray(path.read_bytes())
    f32=lambda value:struct.unpack('<f',struct.pack('<f',value))[0]
    unit=f32(3.048)
    original=struct.pack('<4f',f32(11/unit)-1.25,-33/unit,.1,0)
    assert data.count(original)==1
    struct.pack_into('<4f',data,data.index(original),start[0]/unit,start[1]/unit,(start[2]+.1)/unit,yaw)
    path.write_bytes(data)
    session=runner.play(tmp_path,seconds=seconds,input='walk-forward')
    places=session.places()
    assert session.deaths(0)==0,session.tails()
    assert max(point[axis]*unit for point in places)>=goal,(name,places)
    assert any(point[axis]*unit>=goal and point[2]*unit>-.1 for point in places),(name,places)
    if name.startswith('depot'):
        assert any(point[2]*unit < -3.8 for point in places),(name,places)
        assert ' underwater ' not in session.log,session.tails()


def test_collision_palette_preserves_solid_volume():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    import orchard
    scene=orchard.build()
    shapes,packed=orchard.collision_palette(scene.solids)
    assert len(shapes)<=100 and len(packed)<=2000
    eps=.0001
    def inside(inner,outer):
        return all(inner[k]>=outer[k]-eps and inner[k]+inner[k+3]<=outer[k]+outer[k+3]+eps for k in range(3))
    assert all(any(inside(box,original) for original in scene.solids) for box in packed)
    # Every cell between the replacement boundaries must be filled: no gap
    # between overlapping shorter pieces, including rotated thin walls.
    for original in scene.solids:
        pieces=[box for box in packed if inside(box,original)]
        cuts=[sorted({original[k],original[k]+original[k+3],
                      *(v for box in pieces for v in (box[k],box[k]+box[k+3]))}) for k in range(3)]
        for x,X in zip(cuts[0],cuts[0][1:]):
            for y,Y in zip(cuts[1],cuts[1][1:]):
                for z,Z in zip(cuts[2],cuts[2][1:]):
                    if min(X-x,Y-y,Z-z)<eps:continue
                    point=((x+X)/2,(y+Y)/2,(z+Z)/2)
                    assert any(all(box[k]-eps<=point[k]<=box[k]+box[k+3]+eps for k in range(3)) for box in pieces),original
