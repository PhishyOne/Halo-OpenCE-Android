"""Surveyed landing/vehicle clearances and the playable native-scenery budget."""
from pathlib import Path
import math
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'stagekit'))
import island_frontier as frontier
import orchard
import island_roads


def test_imported_structures_leave_the_drop_formations_open():
    for kind,x,y,_,yaw in frontier.structures():
        assert yaw == 0  # BOUNDS are the original, unrotated model extents
        a,b,c,d=frontier.BOUNDS[kind]
        for _,lx,ly in orchard.LANDINGS:
            # Four-by-four drop spacing is .75 world units, not .75 metres.
            assert not (x+a-5<lx<x+c+5 and y+b-5<ly<y+d+5),(kind,lx,ly)
        for _,vx,vy,_ in frontier.vehicle_sites():
            assert not (x+a-4<vx<x+c+4 and y+b-4<vy<y+d+4),(kind,vx,vy)


def test_frontier_retains_stock_scenery_and_guaranteed_supplies():
    scene=frontier.build()
    assert not scene.buildings and not scene.tree_centers
    assert len(scene.native_scenery)<1500
    assert len({p['tag'] for p in scene.native_scenery})+len(orchard.collision_groups(scene,64))<=100
    assert not any(kind in ('outpost','pillbox') for kind,_,_,_,_ in frontier.structures())
    assert all(all(math.isfinite(n) for n in p['position_m']) for p in scene.native_scenery)
    assert sum(n.startswith('br_fixed_') for n,p in scene.loot)>=50
    assert len(scene.loot)<256
    assert sum(map(len,scene.faces.values()))<40000
    assert all(not any(a<x<a+w and b<y<b+d and c<z<c+h
                       for a,b,c,w,d,h in scene.solids) for _,(x,y,z) in scene.loot)


def test_whole_island_cover_and_connected_roads():
    from collections import Counter,defaultdict
    forest=frontier.forest(tuple(orchard.LANDINGS))
    cells=Counter((int((x+4000)//1000),int((y+4000)//1000)) for _,x,y,_,_ in forest)
    assert len(cells)==64 and min(cells.values())==64
    assert max(len(boxes) for _,boxes in orchard.collision_groups(frontier.build(),64))<=64
    links=defaultdict(set)
    for p,q in island_roads.segments():links[p].add(q);links[q].add(p)
    seen={island_roads.JUNCTIONS[0]};queue=list(seen)
    for p in queue:
        for q in links[p]-seen:seen.add(q);queue.append(q)
    assert set(island_roads.JUNCTIONS)<=seen
    assert len(frontier.vehicle_sites())>=50
    for x in range(-3900,4000,400):
        for y in range(-3900,4000,400):
            assert min((x-X)**2+(y-Y)**2 for _,X,Y,_,_ in forest)<260**2


if __name__ == '__main__':
    test_imported_structures_leave_the_drop_formations_open()
    test_frontier_retains_stock_scenery_and_guaranteed_supplies()
    test_whole_island_cover_and_connected_roads()
    print('Halo Frontier: landing, vehicle, scenery and supply checks passed')
