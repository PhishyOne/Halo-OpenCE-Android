"""Connected drivable routes and road surfaces clipped to the actual terrain."""
from bisect import bisect_right
from functools import lru_cache
import heapq
import math

from island_ground import elevation, XS, YS, CUTS

JUNCTIONS=[(0,0),(650,0),(-2600,-920),(-1400,-475),(1350,460),(2850,1000),
           (-750,2450),(1800,-1950),(-3200,-2800),(-3100,1700),(-1800,3100),
           (1500,3000),(3250,2600),(3300,-1500),(800,-3000),(-1800,-2900)]
LINKS=[(0,1),(0,3),(3,2),(1,4),(4,5),(0,6),(4,7),
       (8,2),(2,9),(9,10),(10,6),(6,11),(11,12),(12,5),
       (5,13),(13,7),(7,14),(14,15),(15,8),(3,15),(9,6),(7,1)]


def wet(x,y):
    return any(a<x<c and b<y<d for (a,b,c,d),_,_ in CUTS[:2])


def route(start,end):
    start_grid=tuple(round(v/100) for v in start)
    finish=tuple(round(v/100) for v in end)
    queue=[(0,0,start_grid)];cost={start_grid:0};parents={}
    while queue:
        _,spent,p=heapq.heappop(queue)
        if spent!=cost[p]:continue
        if p==finish:break
        x,y=(v*100 for v in p);z=elevation(x,y)
        for dx,dy in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
            q=p[0]+dx,p[1]+dy
            if max(abs(v) for v in q)>36:continue
            X,Y=(v*100 for v in q);distance=math.hypot(X-x,Y-y)
            grade=abs(elevation(X,Y)-z)/distance
            if grade>.24:continue
            if any(wet(x+(X-x)*t,y+(Y-y)*t) for t in (.25,.5,.75)) and not y==Y==0:continue
            next_cost=spent+distance*(1+8*grade)
            if next_cost>=cost.get(q,math.inf):continue
            cost[q]=next_cost;parents[q]=p
            heapq.heappush(queue,(next_cost+100*math.dist(q,finish),next_cost,q))
    if finish not in cost:raise ValueError('No drivable road route',start,end)
    points=[finish]
    while points[-1]!=start_grid:points.append(parents[points[-1]])
    points=[(x*100,y*100) for x,y in reversed(points)]
    if points[0]!=start:points.insert(0,start)
    if points[-1]!=end:points.append(end)
    return points


@lru_cache(maxsize=1)
def segments():
    result={}
    for a,b in LINKS:
        points=route(JUNCTIONS[a],JUNCTIONS[b])
        for p,q in zip(points,points[1:]):
            if p!=q:result[tuple(sorted((p,q)))]=(p,q)
    return tuple(result.values())


def distance(x,y,p,q):
    dx,dy=q[0]-p[0],q[1]-p[1]
    t=max(0,min(1,((x-p[0])*dx+(y-p[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(x-p[0]-t*dx,y-p[1]-t*dy)


def clip(poly,a,b):
    def side(p):return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    result=[]
    for p,q in zip(poly,poly[1:]+poly[:1]):
        P,Q=side(p),side(q)
        if P>=-1e-8:result.append(p)
        if (P<0)!=(Q<0):
            t=P/(P-Q);result.append((p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])))
    return result


def surface(scene,p,q,width,material,offset):
    dx,dy=q[0]-p[0],q[1]-p[1];length=math.hypot(dx,dy)
    nx,ny=-dy/length*width/2,dx/length*width/2
    poly=[(p[0]-nx,p[1]-ny),(q[0]-nx,q[1]-ny),(q[0]+nx,q[1]+ny),(p[0]+nx,p[1]+ny)]
    ix=max(0,bisect_right(XS,min(x for x,y in poly))-1)
    iy=max(0,bisect_right(YS,min(y for x,y in poly))-1)
    for i in range(ix,min(len(XS)-1,bisect_right(XS,max(x for x,y in poly)))):
        for j in range(iy,min(len(YS)-1,bisect_right(YS,max(y for x,y in poly)))):
            if scene.ground.cells[i,j][0]<0:continue  # the existing bridge spans this water
            x,X=XS[i:i+2];y,Y=YS[j:j+2]
            for tri in (((x,y),(X,y),(X,Y)),((x,y),(X,Y),(x,Y))):
                cut=poly
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    cut=clip(cut,a,b)
                    if len(cut)<3:break
                if len(cut)>=3:scene.face(material,*[(x,y,elevation(x,y)+offset) for x,y in cut])


def draw(scene):
    for p,q in segments():
        surface(scene,p,q,14,'verge',.022)
        surface(scene,p,q,9,'road',.045)
