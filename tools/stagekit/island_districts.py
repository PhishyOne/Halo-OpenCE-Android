"""Enterable settlements and real earthworks, with collision following their visible shapes."""
import random
from island_layout import DEPOT, EARTHWORKS, FORTS, VILLAGES
from island_ground import elevation
import millworks


def stairs(scene, x, y, width, length, floor, axis=1, down=True):
    count = round(-floor / .25)
    for i in range(count):
        top = floor + (count-i-1) * (-floor/count)
        if top <= floor + .001:
            continue
        step = i if down else count-i-1
        if axis:
            scene.box('concrete',x,y+step*length/count,floor,width,length/count,top-floor)
        else:
            scene.box('concrete',x+step*length/count,y,floor,length/count,width,top-floor)


def pillbox(scene, x, y):
    floor, ceiling = -1.65, 1.85
    scene.defenses.append((x,y,10,8))
    # Front and rear doors; side firing slits sit at a standing defender's eye height.
    for yy in (y,y+7.65):
        for xx in (x,x+6):scene.box('concrete',xx,yy,floor,4,.35,ceiling-floor)
        scene.box('concrete',x+4,yy,1.50,2,.35,ceiling-1.50)
    for xx in (x,x+9.65):
        scene.box('concrete',xx,y+.35,floor,.35,7.3,-.25-floor)
        scene.box('concrete',xx,y+.35,.65,.35,7.3,ceiling-.65)
        for yy in (y+.35,y+5.8):scene.box('concrete',xx,yy,-.25,.35,1.85,.9)
    scene.box('concrete',x-.25,y-.25,ceiling,10.5,8.5,.45)
    scene.slab('grass',x-.25,y-.25,10.5,8.5,ceiling+.46)
    scene.box('timber',x+.65,y+5.45,floor,1.3,.85,.65)
    scene.indoor_loot([(x+1.3,y+5.8,floor+.72),(x+2,y+2,floor+.08),
                       (x+8,y+2,floor+.08),(x+8,y+5.8,floor+.08)])
    # A rear stairway opens onto the field; the front connects to the trench.
    stairs(scene,x+3,y+8,4,8,floor,down=False)


def buried_depot(scene):
    x,y=DEPOT;floor=-4.0;ceiling=-.5
    for a,b,w,d in [(-18,-62,36,12),(-8,-50,16,8)]:
        scene.box('concrete',x+a,y+b,ceiling,w,d,-ceiling)
        scene.slab('grass',x+a,y+b,w,d,.012)
    # Wide east/west doors and a northern service passage leave three ways out.
    scene.box('concrete',x-18,y-62,floor,36,.35,ceiling-floor)
    for xx in (x-18,x+17.65):
        scene.box('concrete',xx,y-62,floor,.35,2,ceiling-floor)
        scene.box('concrete',xx,y-56,floor,.35,6,ceiling-floor)
    for xx in (x-18,x+2):scene.box('concrete',xx,y-50.35,floor,16,.35,ceiling-floor)
    for xx in (x-8,x+7.65):scene.box('concrete',xx,y-50,floor,.35,8,ceiling-floor)
    for xx in (x-8,x+2):scene.box('concrete',xx,y-42.35,floor,6,.35,ceiling-floor)
    stairs(scene,x-36,y-60,4,18,floor,axis=0)
    stairs(scene,x+18,y-60,4,18,floor,axis=0,down=False)
    stairs(scene,x-2,y-42,4,16,floor,down=False)
    for xx in (-14,11):
        scene.box('timber',x+xx,y-60,floor,2,1,.65)
        scene.box('steel',x+xx,y-53,floor,2,.8,.85)
        scene.indoor_loot([(x+xx+.5,y-59.5,floor+.72),(x+xx+.5,y-52.6,floor+.92),
                           (x+xx+3,y-59,floor+.08),(x+xx+3,y-53,floor+.08)])
    scene.box('steel',x-6,y-47,floor,1.3,2,.85)
    scene.indoor_loot([(x-5.5,y-46,floor+.92),(x+5,y-47,floor+.08),
                       (x-4,y-49,floor+.08),(x+4,y-49,floor+.08)])
    scene.underground.append(('buried_depot',x-18,y-62,36,20,floor,
                              [(x-36,y-58,0),(x+36,y-58,0),(x,y-26,0)]))


def populate(scene, landings):
    for name,cx,cy,buildings in VILLAGES:
        millworks.road(scene,[(cx-60,cy-20),(cx+60,cy-20)])
        for dx,dy,w,d,h,wall,roof,kind in buildings:
            x,y=cx+dx,cy+dy
            scene.building(x,y,w,d,h,wall,roof,kind=='barn')
            scene.furnish(len(scene.buildings)+1,x,y,w,d,h,kind)
            scene.slab('lane',x+w*.5-1.5,y-6,3,6,.024)
        # A second lane ties the northern rooms to the open landing square.
        scene.slab('lane',cx-3,cy-20,6,46,.026)
    for _,cx,cy in FORTS:
        for dx in (-56,42):pillbox(scene,cx+dx,cy+28)
        stairs(scene,cx-60,cy+18,4,8,-1.65,axis=0)
        stairs(scene,cx+55,cy+13,4,8,-1.65,axis=0,down=False)
        scene.trenches.append((cx-60,cy+13,123,31,-1.65))
        for xx in (-44,-20,20,44):
            scene.box('field',cx+xx,cy+10,0,2.0,.8,.65)
    buried_depot(scene)
    # Small groves give each settlement a silhouette without blocking its drops or exits.
    rng=random.Random(94821)
    for _,cx,cy,_ in VILLAGES:
        for _ in range(8):
            x=cx+rng.choice((-1,1))*rng.uniform(66,103);y=cy+rng.uniform(-65,63)
            if any((x-X)**2+(y-Y)**2<12**2 for _,X,Y in landings):continue
            if any(a-3<x<c+3 and b-3<y<d+3 for (a,b,c,d),_,_ in EARTHWORKS):continue
            scene.tree(x,y,rng.randrange(3)==0,rng)
