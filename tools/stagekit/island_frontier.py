"""Halo scenery placements on the surveyed island, in metres, Z up.

Only tag names and placement data belong here. Original models, textures and
collision are supplied privately to royale_release, never baked into boxes.
"""
import math
import random

from island_ground import Ground, CUTS, elevation

ASSETS = {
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
}
CENTERS = [(0, 0), (650, 0), (-2600, -920), (-1400, -475),
           (1350, 460), (2850, 1000), (-750, 2450), (1800, -1950)]
# Original model extents, used to keep foliage and outdoor supplies outside walls.
BOUNDS = {'outpost': (-31,-30,54,30), 'pelican_base': (-19,-26,19,10),
          'covenant_base': (-24,-16,9,30), 'forerunner_base': (-17,-19,23,20),
          'beam': (-17,-52,18,24), 'pillbox': (-13,-13,13,13)}


def structures():
    # The outpost's traversable floor is 1.3 m above its modelling origin.
    # Lower its foundation so the original west/east entrances meet the plain.
    result = [('outpost',-22,59,-1.3,0), ('pelican_base',62,48,0,0),
              ('pillbox',-70,-63,0,0), ('beam',72,-48,0,0),
              ('outpost',476,58,-1.3,0), ('outpost',800,58,-1.3,0),
              ('covenant_base',950,55,0,0), ('forerunner_base',1120,60,1.08,0)]
    for i,(x,y) in enumerate(CENTERS[2:]):
        kind = ('pelican_base','covenant_base','forerunner_base')[i % 3]
        result.append((kind,x-35,y+40,1.08 if kind=='forerunner_base' else 0,0))
        result.append(('pillbox',x+40,y-40,0,0))
        if i in (0,3):
            result.append(('beam',x+40,y+40,0,0))
    return result


def placements(landings):
    from millworks import VEHICLES
    rng = random.Random(1030619)
    result = []
    footprints = []
    def place(kind,x,y,z=0,yaw=0):
        result.append({'tag': ASSETS[kind], 'position_m': [x,y,elevation(x,y)+z],
                       'yaw_degrees': yaw})
    for kind,x,y,z,yaw in structures():
        place(kind,x,y,z,yaw)
        a,b,c,d=BOUNDS[kind]
        footprints.append((x+a,y+b,x+c,y+d))
    def clear(x,y,margin):
        if -320<x<1420 and abs(y)<9:return False
        if any((x-X)**2+(y-Y)**2<12**2 for _,X,Y in landings):return False
        if any((x-X)**2+(y-Y)**2<10**2 for _,X,Y,_ in VEHICLES):return False
        if any(a-margin<x<c+margin and b-margin<y<d+margin for a,b,c,d in footprints):return False
        return not any(a-margin<x<c+margin and b-margin<y<d+margin for (a,b,c,d),_,_ in CUTS[:2])
    # Original trees retain their own model LODs, shaders and collision.
    forests=[(-3250,-2300),(-3150,1600),(-1900,1800),(-900,-2500),(550,-1800),
             (2200,-2800),(3000,-400),(3100,2250),(800,2650),(-2150,-2300),
             (1200,1100),(-1500,500)]
    belts=[(x+105,y+90,120,58) for x,y in CENTERS]
    belts += [(x,y,230,40) for x,y in forests]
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
    return result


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
    scene.native_scenery=placements(LANDINGS)
    footprints=[(x+BOUNDS[k][0],y+BOUNDS[k][1],x+BOUNDS[k][2],y+BOUNDS[k][3])
                for k,x,y,_,_ in structures()]
    # Outdoor loot is deliberately surveyed clear of imported collision. Interior
    # loot is added only after floor/entrance acceptance, rather than through walls.
    for district,(cx,cy) in enumerate(CENTERS):
        count=0
        for dx in (-60,-20,20,60):
            for dy in (-60,-20,20,60):
                x,y=cx+dx,cy+dy
                if any(a-3<x<c+3 and b-3<y<d+3 for a,b,c,d in footprints):continue
                category='wild' if count % 3 == 2 else 'fixed'
                scene.loot.append((f'br_{category}_{district:02d}_{count:02d}',(x,y,elevation(x,y)+.08)))
                count+=1
    return scene
