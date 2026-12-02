"""Halo scenery placements on the surveyed island, in metres, Z up.

Only tag names and placement data belong here. Original models, textures and
collision are supplied privately to royale_release, never baked into boxes.
"""
import math
import random
from functools import lru_cache

from island_ground import Ground, CUTS, elevation
import island_roads

ASSETS = {
    'icefields': r'scenery\icefields_base\icefields_base',
    'outpost': r'scenery\human_outpost\human_outpost',
    'pelican_base': r'scenery\pelican_base\pelican base',
    'covenant_base': r'scenery\covenant_base\covenantbase',
    'forerunner_base': r'scenery\bloodgulch_base\bloodgulch_base',
    'beam': r'scenery\beamstructure\beamstructure',
    'pillbox': r'scenery\pillbox\pillbox',
    'pine': r'scenery\trees\tree_pine\tree_pine',
    'pine_tall': r'scenery\trees\tree_pine_tall\tree_pine_tall',
    'leafy': r'scenery\trees\tree_leafy\tree_leafy',
    'leafy_wide': r'scenery\trees\tree_leafy_doublewide\tree_leafy_doublewide',
    'rock': r'scenery\rocks\boulder_moss_large\boulder_moss_large',
    'granite': r'scenery\rocks\boulder_granite_medium\boulder_granite_medium',
    'shrub': r'scenery\shrubs\shrub_large\shrub_large',
    'barricade': r'scenery\h_barricade_small\h_barricade_small',
    'fern': r'scenery\plants\plant fern\plant fern',
    'small_shrub': r'scenery\shrubs\shrub_small\shrubsmall',
}
CENTERS = [(0, 0), (650, 0), (-2600, -920), (-1400, -475),
           (1350, 460), (2850, 1000), (-750, 2450), (1800, -1950)]
# Original model extents, used to keep foliage and outdoor supplies outside walls.
BOUNDS = {'outpost': (-31,-30,54,30), 'pelican_base': (-19,-26,19,10),
          'icefields': (-44,-31,43,31),
          'covenant_base': (-24,-16,9,30), 'forerunner_base': (-17,-19,23,20),
          'beam': (-17,-52,18,24), 'pillbox': (-13,-13,13,13)}


def structures():
    result = [('icefields',-12,61,0,0), ('pelican_base',62,48,0,0),
              ('forerunner_base',-66,-61,1.08,0), ('beam',72,-48,0,0),
              ('forerunner_base',476,58,1.08,0), ('icefields',800,65,0,0),
              ('covenant_base',950,55,0,0), ('forerunner_base',1120,60,1.08,0)]
    for i,(x,y) in enumerate(CENTERS[2:]):
        kind = ('icefields','pelican_base','forerunner_base')[i % 3]
        result.append((kind,x-22,y+40,1.08 if kind=='forerunner_base' else 0,0))
        result.append(('forerunner_base',x+40,y-40,1.08,0))
        if i in (0,3):
            result.append(('beam',x+45,y+40,0,0))
    return result


def footprints():
    return [(x+BOUNDS[k][0],y+BOUNDS[k][1],x+BOUNDS[k][2],y+BOUNDS[k][3])
            for k,x,y,_,_ in structures()]


@lru_cache(maxsize=1)
def vehicle_sites():
    rng=random.Random(104771)
    candidates={}
    for p,q in island_roads.segments():
        dx,dy=q[0]-p[0],q[1]-p[1];length=math.hypot(dx,dy)
        for t in (.25,.75):
            side=rng.choice((-1,1));x=p[0]+dx*t-dy/length*side*17;y=p[1]+dy*t+dx/length*side*17
            if island_roads.wet(x,y):continue
            if any(a-8<x<c+8 and b-8<y<d+8 for a,b,c,d in footprints()):continue
            heights=[elevation(x+X,y+Y) for X,Y in ((-4,-3),(4,-3),(-4,3),(4,3))]
            if max(heights)-min(heights)>1:continue
            cell=(int((x+4000)//1000),int((y+4000)//1000))
            candidates.setdefault(cell,[]).append((x,y,math.degrees(math.atan2(dy,dx))))
    selected=[]
    for cell,sites in sorted(candidates.items()):
        rng.shuffle(sites)
        for x,y,yaw in sites[:2]:selected.append(('ghost' if rng.random()<.25 else 'warthog',x,y,yaw))
    rng.shuffle(selected)
    return tuple(selected[:80])


def placements(landings):
    rng = random.Random(1030619)
    result = []
    bounds = footprints()
    def place(kind,x,y,z=0,yaw=0):
        result.append({'tag': ASSETS[kind], 'position_m': [x,y,elevation(x,y)+z],
                       'yaw_degrees': yaw})
    for kind,x,y,z,yaw in structures():
        place(kind,x,y,z,yaw)
    def clear(x,y,margin):
        if -320<x<1420 and abs(y)<9:return False
        if any((x-X)**2+(y-Y)**2<12**2 for _,X,Y in landings):return False
        if any((x-X)**2+(y-Y)**2<10**2 for _,X,Y,_ in vehicle_sites()):return False
        if any(a-margin<x<c+margin and b-margin<y<d+margin for a,b,c,d in bounds):return False
        if any(island_roads.distance(x,y,p,q)<12 for p,q in island_roads.segments()):return False
        return not any(a-margin<x<c+margin and b-margin<y<d+margin for (a,b,c,d),_,_ in CUTS[:2])
    # Original trees retain their own model LODs, shaders and collision.
    forests=[(-3250,-2300),(-3150,1600),(-1900,1800),(-900,-2500),(550,-1800),
             (2200,-2800),(3000,-400),(3100,2250),(800,2650),(-2150,-2300),
             (1200,1100),(-1500,500)]
    belts=[(x+105,y+90,120,24) for x,y in CENTERS]
    belts += [(x,y,230,14) for x,y in forests]
    trees=[]
    for cx,cy,radius,count in belts:
        placed=0
        for _ in range(count*12):
            a=rng.random()*math.tau;r=radius*math.sqrt(rng.random())
            x,y=cx+math.cos(a)*r,cy+math.sin(a)*r
            if not clear(x,y,8) or any((x-X)**2+(y-Y)**2<7**2 for X,Y in trees):continue
            place(rng.choice(('pine','pine_tall','leafy','leafy_wide')),x,y,yaw=rng.randrange(360))
            trees.append((x,y));placed+=1
            if placed==count:break
    for cx,cy in CENTERS:
        placed=0
        for _ in range(300):
            a=rng.random()*math.tau;r=rng.uniform(20,160)
            x,y=cx+math.cos(a)*r,cy+math.sin(a)*r
            if not clear(x,y,6):continue
            place(rng.choice(('rock','granite','shrub')),x,y,yaw=rng.randrange(360))
            placed+=1
            if placed==16:break
    # Original small plants are separate short-range scenery. Grass uses the
    # native detail-object renderer, outside the scenery object pool.
    for cy in range(8):
        for cx in range(8):
            for i in range(6):
                x=-3900+cx*1000+rng.uniform(0,800);y=-3900+cy*1000+rng.uniform(0,800)
                if clear(x,y,2):place('fern',x,y,yaw=rng.randrange(360))
    for cx,cy in CENTERS:
        for i in range(64):
            a=rng.random()*math.tau;r=rng.uniform(18,150);x=cx+math.cos(a)*r;y=cy+math.sin(a)*r
            if clear(x,y,2):place('small_shrub' if i%4==0 else 'fern',x,y,yaw=rng.randrange(360))
    return result


@lru_cache(maxsize=1)
def forest(landings):
    """64 trees per square kilometre, stratified across every island sector."""
    rng=random.Random(1041840);result=[];bounds=footprints();vehicles=vehicle_sites()
    for cy in range(8):
        for cx in range(8):
            points=[]
            for iy in range(8):
                for ix in range(8):
                    for attempt in range(100):
                        x=-4000+cx*1000+ix*125+rng.uniform(15,110)
                        y=-4000+cy*1000+iy*125+rng.uniform(15,110)
                        if island_roads.wet(x,y):continue
                        if any(a-12<x<c+12 and b-12<y<d+12 for a,b,c,d in bounds):continue
                        if any((x-X)**2+(y-Y)**2<14**2 for _,X,Y in landings):continue
                        if any((x-X)**2+(y-Y)**2<12**2 for _,X,Y,_ in vehicles):continue
                        if any(island_roads.distance(x,y,p,q)<13 for p,q in island_roads.segments()):continue
                        points.append(('pine' if rng.random()<.58 else 'leafy',x,y,elevation(x,y),rng.uniform(0,360)))
                        break
            result.extend(points)
    return tuple(result)


def build():
    # Keep the historic farm fixture available for regression tests. The release
    # style supplies only terrain/bridge here; its buildings are native scenery.
    from orchard import Sector, LANDINGS
    import millworks
    scene=Sector()
    scene.ground=Ground(cuts=CUTS[:2])
    scene.ground.draw(scene)
    scene.ground.coast(scene)
    millworks.road(scene,[(-300,0),(348,0)])
    millworks.crossing(scene)
    island_roads.draw(scene)
    scene.vehicles=vehicle_sites()
    scene.native_scenery=placements(LANDINGS)
    bounds=footprints()
    scene.forest=forest(tuple(LANDINGS))
    for kind,x,y,z,yaw in scene.forest:
        radius=.45 if kind=='pine' else .65
        scene.solids.append((x-radius,y-radius,z,radius*2,radius*2,3.5))
    # Outdoor loot is deliberately surveyed clear of imported collision. Interior
    # loot is added only after floor/entrance acceptance, rather than through walls.
    for district,(cx,cy) in enumerate(CENTERS):
        count=0
        for dx in (-60,-20,20,60):
            for dy in (-60,-20,20,60):
                x,y=cx+dx,cy+dy
                if any(a-3<x<c+3 and b-3<y<d+3 for a,b,c,d in bounds):continue
                category='wild' if count % 3 == 2 else 'fixed'
                scene.loot.append((f'br_{category}_{district:02d}_{count:02d}',(x,y,elevation(x,y)+.08)))
                count+=1
    for i,(_,x,y,_) in enumerate(scene.vehicles):
        X,Y=x+5,y+5
        if not any((X-a)**2+(Y-b)**2<3**2 for _,a,b,_,_ in scene.forest):
            scene.loot.append((f'br_gun_road_{i:02d}',(X,Y,elevation(X,Y)+.08)))
    # Every landing gets an actual weapon nearby, rather than a chance at ammo.
    for i,(_,cx,cy) in enumerate(LANDINGS):
        for dx,dy in ((6,5),(-6,5),(6,-5),(-6,-5),(10,0),(0,10)):
            x,y=cx+dx,cy+dy
            if any(a-2<x<c+2 and b-2<y<d+2 for a,b,c,d in bounds):continue
            if any((x-a)**2+(y-b)**2<3**2 for _,a,b,_,_ in scene.forest):continue
            scene.loot.append((f'br_gun_land_{i:02d}',(x,y,elevation(x,y)+.08)));break
        else:raise ValueError('No clear guaranteed landing weapon',i)
    return scene
