"""Dense local cover and connected tree belts, sampled on the actual ground mesh."""
import math
import random
from island_ground import CUTS,elevation

def populate(scene,landings,centers):
    rng=random.Random(951807)
    trees=[]
    def allowed(x,y,margin):
        if -320<x<1420 and abs(y)<7:return False
        if any((x-X)**2+(y-Y)**2<12**2 for _,X,Y in landings):return False
        if any(a-margin<x<a+w+margin and b-margin<y<b+d+margin for a,b,w,d in scene.buildings+scene.defenses):return False
        return not any(a-margin<x<c+margin and b-margin<y<d+margin for (a,b,c,d),_,_ in CUTS)
    forests=[(-3250,-2300),(-3150,1600),(-1900,1800),(-900,-2500),(550,-1800),
             (2200,-2800),(3000,-400),(3100,2250),(800,2650),(-2150,-2300),(1200,1100),(-1500,500)]
    belts=[(x+95,y+70,120,75) for x,y in centers]
    belts += [(x,y,230,50) for x,y in forests]
    for cx,cy,radius,count in belts:
        placed=0
        for attempt in range(count*9):
            angle=rng.random()*math.tau;r=radius*math.sqrt(rng.random())
            x,y=cx+math.cos(angle)*r,cy+math.sin(angle)*r
            if not allowed(x,y,3) or any((x-X)**2+(y-Y)**2<5.5**2 for X,Y in trees):continue
            scene.tree(x,y,rng.random()<.38,rng);trees.append((x,y));placed+=1
            if placed>=count:break
    # Most ground cover belongs where players land, search and move between rooms.
    for district,(cx,cy) in enumerate(centers):
        for i in range(330):
            a=rng.random()*math.tau;r=rng.uniform(7,150)
            x,y=cx+math.cos(a)*r,cy+math.sin(a)*r
            if not allowed(x,y,.5):continue
            z=elevation(x,y)
            if i%7==0:
                radius,height=rng.uniform(.8,1.6),rng.uniform(.65,1.3)
                ring=[(x+radius*math.cos(a+k*math.tau/5),y+radius*math.sin(a+k*math.tau/5),z+height*.45) for k in range(5)]
                for k in range(5):
                    scene.face('shrub',ring[k],ring[(k+1)%5],(x+.15,y,z+height))
                    scene.face('shrub_dark',ring[(k+1)%5],ring[k],(x,y,z+.03))
            else:
                mat='grass_'+str(district%4)
                for k in range(2):
                    angle=a+k*1.7;dx,dy=math.cos(angle),math.sin(angle)
                    blade=[(x-.36*dx,y-.36*dy,z+.02),(x+.36*dx,y+.36*dy,z+.02),
                           (x+.18*dy,y-.18*dx,z+rng.uniform(.35,.75))]
                    scene.face(mat,*blade);scene.face(mat,*reversed(blade))
    scene.vegetation_trees=len(trees)
