"""Original Halo detail grass, packed into the engine's nearby render cells."""
from collections import defaultdict
from functools import lru_cache
import math
import random

from island_ground import elevation
import island_roads

UNIT=3.048
CELL=8*UNIT
COLLECTIONS=(r'effects\detail_objects\grass_field\grass_field',
             r'effects\detail_objects\grass_small\grass_small')


@lru_cache(maxsize=1)
def points():
    import island_frontier,orchard
    rng=random.Random(1051841);result=[];bounds=island_frontier.footprints()
    loot=island_frontier.build().loot
    road_cells=defaultdict(list)
    for p,q in island_roads.segments():
        for cx in range(math.floor((min(p[0],q[0])-8)/100),math.floor((max(p[0],q[0])+8)/100)+1):
            for cy in range(math.floor((min(p[1],q[1])-8)/100),math.floor((max(p[1],q[1])+8)/100)+1):
                road_cells[cx,cy].append((p,q))
    def place(x,y):
        if not (-3990<x<3990 and -3990<y<3990) or island_roads.wet(x,y):return
        if any(a-1<x<c+1 and b-1<y<d+1 for a,b,c,d in bounds):return
        if any(island_roads.distance(x,y,p,q)<6 for p,q in road_cells[math.floor(x/100),math.floor(y/100)]):return
        if any((x-X)**2+(y-Y)**2<1.5**2 for _,(X,Y,_) in loot):return
        result.append((x,y,elevation(x,y)-.035,rng.randrange(2),rng.randrange(32)))
    # A sparse base throughout the island, with dense, irregular understory
    # around every tree and grass belts beside the entire road network.
    for cy in range(8):
        for cx in range(8):
            for i in range(100):place(-3990+cx*1000+rng.random()*980,-3990+cy*1000+rng.random()*980)
    trees=list(island_frontier.forest(tuple(orchard.LANDINGS)))
    trees += [(None,*p['position_m'],0) for p in island_frontier.placements(orchard.LANDINGS) if '\\trees\\' in p['tag']]
    for _,x,y,_,_ in trees:
        for i in range(48):
            a=rng.random()*math.tau;r=rng.uniform(1.4,11)
            place(x+math.cos(a)*r,y+math.sin(a)*r)
    for p,q in island_roads.segments():
        dx,dy=q[0]-p[0],q[1]-p[1];length=math.hypot(dx,dy)
        for i in range(max(1,int(length/3))):
            t=(i+rng.random())/max(1,int(length/3))
            for side in (-1,1):
                for j in range(3):
                    r=side*rng.uniform(7,19)
                    place(p[0]+dx*t-dy/length*r,p[1]+dy*t+dx/length*r)
    for x,y in island_frontier.CENTERS:
        for i in range(25000):
            a=rng.random()*math.tau;r=150*math.sqrt(rng.random())
            place(x+math.cos(a)*r,y+math.sin(a)*r)
    return tuple(result)


def packed_cells():
    cells=defaultdict(lambda:defaultdict(list))
    for x,y,z,layer,sprite in points():
        xyz=(x/CELL,y/CELL,z/CELL);key=tuple(math.floor(v) for v in xyz)
        pos=tuple(max(0,min(255,round((v-c)*255))) for v,c in zip(xyz,key))
        cells[key][layer].append((*pos,sprite,65535))
    return [(key,dict(layers)) for key,layers in sorted(cells.items())]


def prepare(authored,scenario_path):
    from reclaimer.hek.defs.sbsp import sbsp_def
    from reclaimer.hek.defs.scnr import scnr_def
    import royale_release
    path=royale_release.tag_file(authored,scenario_path+'.scenario')
    tag=scnr_def.build(filepath=path);s=tag.data.tagdata
    if s.detail_object_collection_palette.STEPTREE:
        raise ValueError('Expected an island with no pre-existing grass layers')
    for name in COLLECTIONS:
        s.detail_object_collection_palette.STEPTREE.append()
        s.detail_object_collection_palette.STEPTREE[-1].name.filepath=name
    tag.serialize(filepath=path,temp=False,backup=False)
    path=royale_release.tag_file(authored,royale_release.BSP)
    tag=sbsp_def.build(filepath=path);block=tag.data.tagdata.detail_objects
    del block.STEPTREE[:];block.STEPTREE.append();data=block.STEPTREE[0]
    total=0
    for (x,y,z),layers in packed_cells():
        data.cells.STEPTREE.append();cell=data.cells.STEPTREE[-1]
        cell[:]=[x,y,z,0,sum(1<<i for i in layers),total,len(data.counts.STEPTREE)]
        for layer,instances in sorted(layers.items()):
            data.counts.STEPTREE.append();data.counts.STEPTREE[-1][0]=len(instances)
            data.z_reference_vectors.STEPTREE.append();data.z_reference_vectors.STEPTREE[-1][:]=[0.,0.,1.,0.]
            for instance in instances:
                data.instances.STEPTREE.append()
                data.instances.STEPTREE[-1][:]=[v-256 if v>127 else v for v in instance[:4]]+[-1]
                total+=1
    data.flags.data=1
    tag.serialize(filepath=path,temp=False,backup=False)
    print('Native grass:',total,'tufts in',len(data.cells.STEPTREE),'render cells',flush=True)
    return {name+'.detail_object_collection' for name in COLLECTIONS}
