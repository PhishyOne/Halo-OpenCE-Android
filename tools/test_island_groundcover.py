"""Check ground cover against real detail-renderer and map budgets."""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'stagekit'))
import island_groundcover as grass
import island_frontier as frontier
import orchard


def test_dense_groundcover_fits_native_cells():
    points=grass.points();cells=grass.packed_cells()
    assert len(points)>450000
    assert len({(int((x+4000)//1000),int((y+4000)//1000)) for x,y,*_ in points})==64
    assert len(points)*6+len(cells)*32+sum(len(layers)*18 for _,layers in cells)<5*1024**2
    xy=Counter()
    for key,layers in cells:
        xy[key[:2]]+=sum(map(len,layers.values()))
        assert all(0<len(group)<32768 for group in layers.values())
        assert all(all(0<=v<=255 for v in row[:4]) for group in layers.values() for row in group)
    # Conservative 3x3 camera window includes all elevations and both layers.
    assert max(sum(xy.get((x+dx,y+dy),0) for dx in (-1,0,1) for dy in (-1,0,1)) for x,y in xy)<4096
    scene=frontier.build()
    assert len(scene.native_scenery)+len(orchard.collision_groups(scene,64))<2000
    guns=[p for name,p in scene.loot if name.startswith('br_gun_')]
    assert len(guns)>=90 and len(scene.loot)<=256
    for _,x,y in orchard.LANDINGS:
        assert min((x-X)**2+(y-Y)**2 for X,Y,_ in guns)<12**2


if __name__=='__main__':
    test_dense_groundcover_fits_native_cells()
    print('Native grass budgets, island coverage and guaranteed landing weapons passed')
