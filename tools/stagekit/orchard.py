"""Orchard Crossing. Geometry and solid boxes in metres, Z up."""
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import millworks
from island_ground import Ground, elevation, CUTS
from island_visibility import partition
import island_districts
import island_vegetation
import island_materials
import island_mesh

COLORS = dict(meadow=0x748351, field=0xaf995f, furrow=0x978551, verge=0x948771,
              road=0x545857, lane=0xb5a184, plaster=0xc3b8a3, brick=0x945e48,
              roof=0x904d39, slate=0x53616a, timber=0x705545, trim=0xe0d6bc,
              bark=0x59493a, pine=0x355440, needle=0x44634a, leaf=0x617d45, crown=0x7e904e,
              steel=0x606d70, water=0x3e7279, ripple=0x789b97, silt=0x786e55, bank=0x716d4d,
              grass=0x70804f, stripe=0xc0ae74, drum=0x885e4c,
              floorboard=0x96795f, plank=0xa4876d, concrete=0x8b8a83)

COLORS.update(island_materials.COLORS)
COLORS.update({name+'_shade':island_materials.shaded_rgb(COLORS[name])
               for name in island_materials.SHADED})

# Each clearing accommodates a four-by-four group of landing positions.
LANDINGS = [
    ('west_cottage', -39, 1), ('east_cottage', -17, 0),
    ('south_cottage', -32, -33), ('barnyard', 18, -45),
    ('pump_house', 37, -29), ('water_tower', 31, -49),
    ('field_gate', 18, 10), ('orchard_lane', -54, 24),
]


# Outlying destinations give cross-island flights several approaches to supplies.
OUTPOSTS = [
    ('west_hayfield', -2600, -920, 'cache'),
    ('south_farm', -1400, -475, 'house'),
    ('east_farm', 1350, 460, 'house'),
    ('east_field', 2850, 1000, 'cache'),
    ('north_meadow', -750, 2450, 'cache'),
    ('south_grange', 1800, -1950, 'house'),
]
for name, x, y, _ in OUTPOSTS:
    for side,dx,dy in [('west',-8,-8), ('east',8,-8), ('left',-12,2), ('right',12,2)]:
        LANDINGS.append((name+'_'+side,x+dx,y+dy))
LANDINGS.extend(millworks.LANDINGS)


class Sector:
    def __init__(self):
        self.faces = defaultdict(list)
        self.solids = []
        self.loot = []
        self.buildings = []
        self.building_rooms = []
        self.defenses = []
        self.underground = []
        self.trenches = []
        self.room_count = 0
        self.tree_centers = []
        self.ground = Ground()

    def face(self, mat, *points):
        if mat in island_materials.SHADED:
            a,b,c=points[:3]
            u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
            normal=[u[(k+1)%3]*v[(k+2)%3]-u[(k+2)%3]*v[(k+1)%3] for k in range(3)]
            length=math.sqrt(sum(n*n for n in normal))
            if length and sum(n*s for n,s in zip(normal,(.5,-.35,.79)))/length < .15:
                mat += '_shade'
        for i in range(1, len(points)-1):
            self.faces[mat].append((points[0], points[i], points[i+1]))

    def slab(self, mat, x, y, w, d, z):
        self.face(mat, (x,y,z), (x+w,y,z), (x+w,y+d,z), (x,y+d,z))

    def box(self, mat, x, y, z, w, d, h, solid=True):
        base = [(x,y,z), (x+w,y,z), (x+w,y+d,z), (x,y+d,z)]
        top = [(a,b,z+h) for a,b,_ in base]
        self.face(mat, *top)
        self.face(mat, *reversed(base))
        for i in range(4):
            j = (i+1) % 4
            self.face(mat, base[i], base[j], top[j], top[i])
        if solid:
            self.solids.append((x,y,z,w,d,h))

    def building(self, x, y, w, d, h, mat, roof, barn=False):
        # The door faces south. The side window is a real opening cut into the wall.
        t = 0.35
        door = 3.8 if barn else 1.9
        lintel = 3.5 if barn else 3.15
        side = (w-door)/2
        self.box(mat,x,y,0,side,t,h)
        self.box(mat,x+side+door,y,0,side,t,h)
        self.box(mat,x+side,y,lintel,door,t,h-lintel)
        self.box(mat,x,y+d-t,0,w,t,h)
        for xx in (x,x+w-t):
            end = (d-2.4)/2
            self.box(mat,xx,y+t,0,t,end-t,h)
            self.box(mat,xx,y+d-end,0,t,end-t,h)
            self.box(mat,xx,y+end,0,t,2.4,1.1)
            self.box(mat,xx,y+end,2.45,t,2.4,h-2.45)
            self.box('trim',xx-0.06,y+end-0.12,1.04,t+0.12,2.64,0.10,False)
        # A ceiling caps the walkable interior beneath the pitched shell.
        self.box('timber',x,y,h,w,d,0.18)
        lo, hi = x-0.45, x+w+0.45
        front, back, ridge = y-0.45,y+d+0.45,x+w/2
        peak = h+w*0.31
        for yy,rev in [(front,False),(back,True)]:
            pts=[(lo,yy,h),(hi,yy,h),(ridge,yy,peak)]
            self.face(mat, *(pts[::-1] if rev else pts))
        self.face(roof,(lo,front,h),(ridge,front,peak),(ridge,back,peak),(lo,back,h))
        self.face(roof,(ridge,front,peak),(hi,front,h),(hi,back,h),(ridge,back,peak))
        if not barn:
            self.box('brick',x+w*0.69,y+d*0.7,h,0.8,0.8,w*0.30+0.8,False)

    def furnish(self, number, x, y, w, d, h, kind):
        self.buildings.append((x,y,w,d))
        # Thin floor finishes sit on the continuous walkable ground plane.
        if kind == 'house':
            for row in range(16):
                self.slab('plank' if row % 3 == 0 else 'floorboard',
                          x, y+row*d/16, w, d/16, .025)
        else:
            self.slab('concrete' if kind == 'utility' else 'lane', x, y, w, d, .025)
        # Each front room opens into a second room. Keep the center aisle clear.
        gap = 3 if kind == 'barn' else 2.35
        side = (w-gap)/2
        divider = y+d*.52
        for xx in (x+.35,x+side+gap):
            self.box('plaster' if kind=='house' else 'timber',xx,divider,0,side-.35,.25,h)
        self.box('timber',x+side,divider,3.15,gap,.25,h-3.15)
        # A low kitchen counter or workbench, and an accessible pickup near its edge.
        self.box('timber',x+.50,y+.85,0,.80,2.0,.72)
        self.box('trim',x+.44,y+.80,.72,.90,2.1,.09)
        if kind=='house':
            self.box('timber',x+.60,y+d-2.75,0,1.30,2.1,.38)
            self.box('slate',x+.60,y+d-2.75,.38,1.30,2.1,.17)
            self.box('trim',x+.65,y+d-1.13,.55,1.20,.40,.12,False)
        elif kind=='barn':
            for i in range(3):
                self.box('field',x+.65+i*1.32,y+d-2.35,0,1.21,1.7,.85)
            self.box('field',x+.85,y+d-2.22,.85,1.25,1.45,.70)
        else:
            self.box('slate',x+.55,y+d-1.88,0,1.4,1.20,.95)
            self.box('bark',x+.80,y+d-1.65,.95,.38,.74,.45)
        self.box('timber',x+w-1.15,y+d-1.85,0,.68,1.25,.60)
        points=[(x+1.28,y+1.72,.84),(x+w-1.55,y+1.55,.08),
                (x+(5.4 if kind=="barn" else 2.35),y+d-1.5,.08),(x+w-1.08,y+d-1.20,.64)]
        self.building_rooms.append(self.indoor_loot(points))

    def indoor_loot(self, points):
        self.room_count += 1
        for i,pos in enumerate(points):
            self.loot.append((f'br_in_{self.room_count:02d}_{i}',pos))
        return self.room_count

    def fence(self, x, y, spans):
        for i in range(spans+1):
            self.box('timber',x+i*3,y,0,.18,.18,1.20)
        for z in (.40,.92):
            self.box('timber',x,y,z,spans*3,.15,.15)

    def water_tower(self,x,y):
        # Four exposed legs keep the approach underneath open.
        for dx in (-2,2):
            for dy in (-2,2):
                self.box('timber',x+dx-.18,y+dy-.18,0,.36,.36,8.3)
        self.box('slate',x-2.7,y-2.7,8.2,5.4,5.4,.3)
        n=12
        rim=[(x+2.6*math.cos(i*2*math.pi/n),y+2.6*math.sin(i*2*math.pi/n),8.5) for i in range(n)]
        top=[(a,b,12.2) for a,b,_ in rim]
        for i in range(n):
            j=(i+1)%n
            self.face('slate',rim[i],rim[j],top[j],top[i])
            self.face('roof',top[i],top[j],(x,y,13.2))

    def tree(self,x,y,pine,rng):
        h=rng.uniform(12,19) if pine else rng.uniform(8,13)
        z = elevation(x,y)
        self.tree_centers.append((x,y,z,h))
        self.box('bark',x-.26,y-.26,z,.52,.52,h*.76,False)
        self.solids.append((x-.26,y-.26,z,.52,.52,6.0 if pine else 4.0))
        if pine:
            for k in range(3):
                radius=(4.2-k*.85)*rng.uniform(.8,1.1);mid=z+h*(.28+k*.20)
                ring=[(x+radius*math.cos(i*math.tau/5),y+radius*math.sin(i*math.tau/5),mid+rng.uniform(-.3,.3)) for i in range(5)]
                for i in range(5):
                    scene_mat='needle' if k==2 else 'pine'
                    self.face(scene_mat,ring[i],ring[(i+1)%5],(x+.12,y,z+h*(.66+k*.16)))
                    self.face('pine',ring[(i+1)%5],ring[i],(x,y,mid-.65))
        else:
            # Keep the original random draws so later trees and their collision
            # positions stay identical. A rounded icosahedron and side lobe
            # replace three pointed crowns using 28 rather than 30 triangles.
            crowns=[(rng.uniform(2.8,4.0),rng.uniform(2.2,3.5),
                     [rng.uniform(-.4,.4) for _ in range(5)]) for _ in range(3)]
            radius=crowns[0][0]*1.2
            cx,cy,mid=x-.35,y+.2,z+h*.70
            depth=h*.29
            upper=[(cx+radius*.894*math.cos(i*math.tau/5),
                    cy+radius*.82*math.sin(i*math.tau/5),mid+depth*.447+crowns[0][2][i]*.2)
                   for i in range(5)]
            lower=[(cx+radius*.894*math.cos((i+.5)*math.tau/5),
                    cy+radius*.82*math.sin((i+.5)*math.tau/5),mid-depth*.447+crowns[1][2][i]*.2)
                   for i in range(5)]
            def leaf_face(a,b,c,center):
                u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
                normal=[u[(k+1)%3]*v[(k+2)%3]-u[(k+2)%3]*v[(k+1)%3] for k in range(3)]
                if sum(normal[k]*((a[k]+b[k]+c[k])/3-center[k]) for k in range(3))<0:
                    b,c=c,b;normal=[-n for n in normal]
                sun=sum(n*s for n,s in zip(normal,(.5,-.35,.79)))
                mat='leaf_dark' if normal[2]<0 and sun<0 else 'crown' if sun>0 else 'leaf'
                self.face(mat,a,b,c)
            for i in range(5):
                j=(i+1)%5
                leaf_face(upper[i],upper[j],(cx+.15,cy,mid+depth),(cx,cy,mid))
                leaf_face(lower[j],lower[i],(cx,cy,mid-depth),(cx,cy,mid))
                leaf_face(upper[i],lower[i],upper[j],(cx,cy,mid))
                leaf_face(lower[i],lower[j],upper[j],(cx,cy,mid))
            cx,cy,mid=x+radius*.55,y-radius*.30,z+h*.64
            r,d=crowns[1][0]*.72,h*.20
            ring=[(cx+r*math.cos(i*math.tau/4),cy+r*math.sin(i*math.tau/4),mid)
                  for i in range(4)]
            for i in range(4):
                j=(i+1)%4
                leaf_face(ring[i],ring[j],(cx,cy,mid+d),(cx,cy,mid))
                leaf_face(ring[j],ring[i],(cx,cy,mid-d),(cx,cy,mid))


def countryside(scene):
    rng = random.Random(13659)
    # Low silhouettes and grass tussocks around the drops give the player
    # near-field motion cues. Keep the center and its landing grid open.
    centers = [(x,y) for _,x,y,_ in OUTPOSTS] + [(-125,95),(168,-94),(563,118)]
    centers += [(x+rng.uniform(-140,140), y+rng.uniform(-140,140))
                for x in range(-3300,3301,950) for y in range(-3300,3301,950)
                if abs(y)>550 or x < -400 or x > 1450]
    for cx,cy in centers:
        for n in range(3):
            a=rng.uniform(0,2*math.pi)
            r=rng.uniform(27,62)
            x,y=cx+r*math.cos(a),cy+r*math.sin(a)
            # Never place solid foliage on a road, inside a building or on a drop.
            if -320<x<1400 and -85<y<100: continue
            if any((x-X)**2+(y-Y)**2 < 12**2 for _,X,Y in LANDINGS): continue
            if any(a-3<x<a+w+3 and b-3<y<b+d+3 for a,b,w,d in scene.buildings): continue
            if any(a-2<x<c+2 and b-2<y<d+2 for (a,b,c,d),_,_ in CUTS): continue
            scene.tree(x,y,n==0,rng)
        for n in range(12):
            a, r = rng.uniform(0,2*math.pi),rng.uniform(8,70)
            x,y = cx+r*math.cos(a),cy+r*math.sin(a)
            if -320<x<1400 and -85<y<100: continue
            # Keep bushes and grass clear of the entire 4x4 landing formation.
            if any((x-X)**2+(y-Y)**2 < 8**2 for _,X,Y in LANDINGS): continue
            if any(a-1.5<x<a+w+1.5 and b-1.5<y<b+d+1.5 for a,b,w,d in scene.buildings): continue
            if any(a-2<x<c+2 and b-2<y<d+2 for (a,b,c,d),_,_ in CUTS): continue
            z=elevation(x,y)
            if n%3 == 0:
                # A low asymmetric bush with a light crown and shaded flanks.
                rad,h=rng.uniform(.65,1.35),rng.uniform(.65,1.15)
                ring=[(x+rad*math.cos(a+k*math.tau/5),y+rad*math.sin(a+k*math.tau/5),z+h*.42)
                      for k in range(5)]
                for k in range(5):
                    scene.face('leaf' if k%2 else 'crown',ring[k],ring[(k+1)%5],(x+.18,y,z+h))
                    scene.face('leaf',ring[(k+1)%5],ring[k],(x,y,z))
            else:
                for k in range(3):
                    angle=a+k*2.4
                    dx,dy=math.cos(angle),math.sin(angle)
                    blade=[(x-.18*dx,y-.18*dy,z),(x+.18*dx,y+.18*dy,z),
                           (x+.28*dy,y-.28*dx,z+rng.uniform(.24,.48))]
                    scene.face('grass',*blade)
                    scene.face('grass',*reversed(blade))


def build():
    s=Sector()
    s.ground.draw(s)
    s.ground.coast(s)
    s.slab('verge',-300,-6.0,600,12.0,.018)
    s.slab('road',-300,-4.4,600,8.8,.035)
    s.slab('lane',-5,-105,7,101,.027)
    s.slab('lane',-5,4,7,108,.027)
    s.slab('field',12,16,83,64,.02)
    for i in range(13):
        s.slab('furrow',14+i*6.1,16,.65,64,.028)
    for x,y,w,d,h,wall,roof,barn in [
        (-43,13,10,8,3.5,'plaster','roof',False),(-22,15,9,8,3.5,'brick','slate',False),
        (-36,-26,10,8,3.5,'plaster','roof',False),(11,-36,14,17,4.5,'timber','roof',True),
        (35,-21,7,6,3.2,'brick','slate',False)]:
        s.building(x,y,w,d,h,wall,roof,barn)
        kind = 'barn' if barn else 'utility' if w==7 else 'house'
        s.furnish(len(s.buildings)+1,x,y,w,d,h,kind)
        s.slab('lane',x+w*.5-1.5,y-3,3,3,.024)
    s.fence(-55,8,4)
    s.fence(-34,8,6)
    s.fence(28,-10,5)
    s.water_tower(36,-41)
    rng=random.Random(6217)
    for row in range(4):
        for col in range(6):
            s.tree(-68+col*8+rng.uniform(-.6,.6),33+row*8+rng.uniform(-.6,.6),False,rng)
    for x,y in [(-69,-31),(-61,-43),(-53,-36),(-65,-55),(-40,-47),(-22,-48),
                (49,-29),(58,-38),(55,-50),(43,-46),(74,8),(86,12),(101,23)]:
        s.tree(x,y,True,rng)
    # Known outdoor supply points have an item every round. Other outdoor
    # sites form a vetted pool; the round seed decides which are occupied.
    for name,x,y in [('tower',40,-40),('barnyard',10,-42),('field_gate',12,10)]:
        s.box('timber',x,y,0,1.3,.85,.65)
        s.loot.append(('br_fixed_'+name,(x+.22,y+.43,.69)))
    for i,(x,y) in enumerate([(-54,37),(-40,54),(-29,40),(-65,48),
            (17,24),(35,42),(64,58),(85,70),(-54,-34),(-57,-50),(51,-35),(44,-43),
            (-74,10),(70,-10),(-13,30),(26,-54)]):
        s.loot.append((f'br_wild_{i:02d}',(x,y,.08)))
    for name,x,y,kind in OUTPOSTS:
        s.slab('field',x-24,y-17,48,37,.02)
        s.slab('lane',x-2,y-16,4,19,.035)
        if kind == 'house':
            s.building(x-5,y+2,10,8,3.5,'plaster','slate')
            s.furnish(len(s.buildings)+1,x-5,y+2,10,8,3.5,'house')
        else:
            s.box('timber',x-2,y+2,0,2,1,.65)
            s.box('field',x+2,y+4,0,1.8,1.2,1)
            s.loot.append(('br_fixed_'+name,(x-1.5,y+2.5,.69)))
        if name not in ('west_hayfield','east_field'):
            s.tree(x-22,y+13,False,rng)
            s.tree(x+22,y+14,True,rng)
    # North Meadow's flat survey pad becomes a second useful village.
    # Keep the central cache and all four landing formations unobstructed.
    millworks.road(s,[(-802,2392),(-702,2392),(-702,2510),(-802,2510),(-802,2392)])
    s.slab('lane',-802,2464,100,4,.027)
    for x,y,w,d,h,wall,roof,kind in [
        (-788,2410,10,9,3.5,'plaster','roof','house'),
        (-765,2410,10,9,3.5,'brick','slate','house'),
        (-732,2410,12,9,3.5,'plaster','roof','house'),
        (-790,2482,11,10,3.5,'brick','slate','house'),
        (-766,2482,10,9,3.5,'plaster','roof','house'),
        (-732,2482,20,15,4.5,'timber','slate','barn')]:
        s.building(x,y,w,d,h,wall,roof,kind=='barn')
        s.furnish(len(s.buildings)+1,x,y,w,d,h,kind)
        s.slab('lane',x+w*.5-1.5,y-7,3,7,.024)
    for x,y in [(-813,2428),(-812,2498),(-692,2440),(-692,2504)]:
        s.tree(x,y,True,rng)
    millworks.populate(s)
    island_districts.populate(s, LANDINGS)
    island_vegetation.populate(s, LANDINGS, [(0,0),(650,0)]+[(x,y) for _,x,y,_ in OUTPOSTS])
    return s


def collision_palette(solids):
    """Fit the CE scenario's 100 scenery definitions without changing any box boundary."""
    boxes = [(*box[:3], *(round(v,5) for v in box[3:])) for box in solids]
    def shape(box):
        w,d,h=box[3:]
        return max(w,d),min(w,d),h
    while True:
        # A centered collision box can rotate by 90 degrees. Share one tag
        # for both wall orientations before splitting any long boxes.
        counts = Counter(shape(box) for box in boxes)
        if len(counts) <= 100:
            return list(counts), boxes
        # Cover one long box with overlapping instances of an existing shorter
        # shape matching its other two axes. Prefer the fewest extra objects.
        options = []
        for large in counts:
            for small in counts:
                axes = [i for i in range(3) if small[i] != large[i]]
                if len(axes) != 1:
                    continue
                axis = axes[0]
                if small[axis] >= large[axis]:
                    continue
                n = math.ceil(large[axis]/small[axis]-1e-8)
                options.append(((n-1)*counts[large], n, large, small, axis))
        if not options:
            raise ValueError("Scenery requires more than 100 collision shapes")
        _, n, large, small, axis = min(options)
        updated = []
        for box in boxes:
            if shape(box) != large:
                updated.append(box)
                continue
            rotated=box[3]<box[4]
            world_axis=1-axis if rotated and axis<2 else axis
            world_shape=(small[1],small[0],small[2]) if rotated else small
            for i in range(n):
                position = list(box[:3])
                position[world_axis] += i*(large[axis]-small[axis])/(n-1)
                updated.append((*position,*world_shape))
        boxes = updated


def grass_texture():
    rng = random.Random(7243)
    size = 128
    values = []
    for y in range(size):
        for x in range(size):
            shade = (6*math.sin(math.tau*(x+2*y)/size) + 4*math.sin(math.tau*(3*x-y)/size)
                     + 3*math.cos(math.tau*(5*y-x)/size) + rng.uniform(-7,7))
            values.append(tuple(round(base+shade) for base in (102,119,67)))
    for _ in range(2600):
        x,y=rng.randrange(size),rng.randrange(size)
        color = rng.choice([(113,134,70),(125,139,82),(138,137,82),(79,96,53),(87,99,61)])
        for k in range(rng.randrange(2,6)):
            values[((y+k)%size)*size+(x+k//2)%size]=color
    while True:
        yield from (0xff000000 | r<<16 | g<<8 | b for r,g,b in values)
        if size == 1: break
        values = [tuple(sum(values[(y+dy)*size+x+dx][c] for dy in (0,1) for dx in (0,1))//4
                        for c in range(3)) for y in range(0,size,2) for x in range(0,size,2)]
        size //= 2


def collision_groups(scene, capacity=48):
    groups=defaultdict(list)
    for box in scene.solids:
        groups[(int((box[0]+4000)//1000),int((box[1]+4000)//1000))].append(box)
    return [((cx*1000-3500,cy*1000-3500,250),boxes[i:i+capacity])
            for (cx,cy),boxes in groups.items() for i in range(0,len(boxes),capacity)]


def write_include(path, style='legacy'):
    if style == 'halo':
        from island_frontier import build as frontier_build
        s=frontier_build()
    elif style == 'legacy':
        s=build()
    else:
        raise ValueError('Unknown island style: '+style)
    clusters, cells, cell_faces, groups = partition(s.faces)
    def point(p): return '{'+','.join(f'{v:.5f}' for v in p)+'}'
    with Path(path).open('w') as f:
        s.ground.write_include(f)
        geometry=island_mesh.indexed(s)
        pixels=[];paints=[];vertex_offset=0
        for (name,faces),(verts,_) in zip(s.faces.items(),geometry):
            size,texels=island_materials.texture(name,COLORS[name]);paints.append((name,COLORS[name],len(faces),len(pixels),size,vertex_offset,len(verts)));pixels.extend(texels);vertex_offset+=len(verts)
        f.write('static const unsigned long material_pixels[] = {\n')
        for i in range(0,len(pixels),16):f.write(','.join(hex(v) for v in pixels[i:i+16])+',\n')
        size,detail=island_materials.texture('field',0x808080)
        f.write('};\nstatic const unsigned long terrain_detail_pixels[] = {\n')
        for i in range(0,len(detail),16):f.write(','.join(hex(v) for v in detail[i:i+16])+',\n')
        f.write('};\nstatic const struct paint paints[] = {\n')
        for row in paints:f.write('{"%s",0x%06x,%d,%d,%d,%d,%d},\n'%row)
        f.write('};\nstatic const struct ce_vertex mesh_vertices[] = {\n')
        for vertices,indices in geometry:
            for v in vertices:
                attributes=[v[:3],v[3:6],v[6:9],v[9:12],v[12:]]
                fields=['{'+','.join(f'{q:.5f}f/3.048f' for q in attributes[0])+'}']
                fields+=['{'+','.join(f'{q:.6f}f' for q in g)+'}' for g in attributes[1:]]
                f.write('{'+','.join(fields)+'},\n')
        f.write('};\nstatic const unsigned short mesh_indices[][3] = {\n')
        for vertices,indices in geometry:
            for tri in indices:f.write('{'+','.join(map(str,tri))+'},\n')
        f.write('};\nstatic const struct cell cells[] = {\n')
        for bounds,count in cells:
            f.write('{'+point(bounds)+','+str(count)+'},\n')
        f.write('};\nstatic const long cell_faces[] = {\n')
        for start in range(0,len(cell_faces),128): f.write(','.join(map(str,cell_faces[start:start+128]))+',\n')
        f.write('};\nstatic const long cluster_groups[] = {\n')
        for start in range(0,len(groups),128): f.write(','.join(map(str,groups[start:start+128]))+',\n')
        f.write('};\nstatic const struct mesh_cluster mesh_clusters[] = {\n')
        for cluster in clusters: f.write('{'+','.join(map(str,cluster))+'},\n')
        chunks=collision_groups(s,64 if style=='halo' else 48)
        if len(chunks)>100:raise ValueError('More than 100 stationary collision groups')
        f.write('};\nstatic const struct stage_solid_group solid_groups[] = {\n')
        offset=0
        for origin,boxes in chunks:
            f.write('{'+point(origin)+','+str(offset)+','+str(len(boxes))+'},\n');offset+=len(boxes)
        f.write('};\nstatic const float collision_boxes[][6] = {\n')
        for _,boxes in chunks:
            for box in boxes:f.write(point(box)+',\n')
        f.write('};\nstatic const struct vehicle_site vehicle_sites[] = {\n')
        for kind,x,y,yaw in getattr(s,'vehicles',millworks.VEHICLES):
            f.write('{"'+kind+'",'+point((x,y,elevation(x,y)+.75))+','+str(math.radians(yaw))+'},\n')
        f.write('};\nstatic const struct map_point landing_sites[] = {\n')
        for name,x,y in LANDINGS: f.write('{"br_land_'+name+'",'+point((x,y,0))+'},\n')
        f.write('};\nstatic const struct map_point loot_sites[] = {\n')
        for name,pos in s.loot: f.write('{"'+name+'",'+point(pos)+'},\n')
        f.write('};\n')
