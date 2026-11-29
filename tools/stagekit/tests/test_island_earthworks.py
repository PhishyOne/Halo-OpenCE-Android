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
