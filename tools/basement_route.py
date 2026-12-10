"""Plan a bounded route between the two donor rooms in an assembled BSP.

The radial probes approximate a standing biped, including its rounded feet.
The real engine must qualify the resulting path, shafts and ascent separately.
"""
import argparse,sys,json,heapq,itertools,time,math
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from map_splice import read_bsp,collision_polygons,triangulate,point_leaf
parser=argparse.ArgumentParser(description='Plan the indoor portion of a private basement traversal. This geometric clearance plan does not substitute for engine acceptance.')
for name in ('bsp','survey','output'):parser.add_argument('--'+name,type=Path,required=True)
parser.add_argument('--maximum-nodes',type=int,default=25000)
args=parser.parse_args()
survey=json.loads(args.survey.read_text());tag=read_bsp(args.bsp)
polys=list(collision_polygons(tag));tris=np.array([p.vertices[:,:3] for p in triangulate(polys)])
norm=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]);tris=tris[norm[:,2]>1e-6]
a=tris[:,0];b=tris[:,1]-a;c=tris[:,2]-a;det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
valid=np.abs(det)>1e-8;a=a[valid];b=b[valid];c=c[valid];det=det[valid]
origin=np.array(survey['openings'][0]);rotation=np.array(survey['rotation']);u=rotation[:,0];v=rotation[:,1];step=.22
csp=tag.data.tagdata.collision_bsp.STEPTREE[0]
planes=np.array([list(p) for p in csp.planes.STEPTREE]);nodes=np.array([list(n) for n in csp.bsp3d_nodes.STEPTREE],dtype=np.int32)
def air(p):
 i=0;depth=0
 while i>=0:
  depth+=1
  if depth>128 or i>=len(nodes):raise ValueError('Invalid BSP traversal')
  plane,back,front=nodes[i];n=planes[plane]
  i=front if n[0]*p[0]+n[1]*p[1]+n[2]*p[2]>=n[3] else back
 return i!=-1

def floor(xy,top):
 delta=xy-a[:,:2];s=(delta[:,0]*c[:,1]-delta[:,1]*c[:,0])/det;t=(b[:,0]*delta[:,1]-b[:,1]*delta[:,0])/det
 z=a[:,2]+b[:,2]*s+c[:,2]*t
 match=(s>=-1e-6)&(t>=-1e-6)&(s+t<=1.000001)&(z<=top+.001)
 return float(z[match].max()) if match.any() else None

def coord(ij):return origin[:2]+u[:2]*ij[0]*step+v[:2]*ij[1]*step
cache={}
def stand(ij,z):
 key=(*ij,round(z,2))
 if key in cache:return cache[key]
 xy=coord(ij)
 delta=xy-a[:,:2];ss=(delta[:,0]*c[:,1]-delta[:,1]*c[:,0])/det;tt=(b[:,0]*delta[:,1]-b[:,1]*delta[:,0])/det
 heights=a[:,2]+b[:,2]*ss+c[:,2]*tt
 match=(ss>=-1e-6)&(tt>=-1e-6)&(ss+tt<=1.000001)&(heights<=z+.24)&(heights>=z-.35)
 for h in sorted(set(heights[match]),reverse=True):
  center=np.r_[xy,h];clear=True
  for height in (.22,.4,.66):
   for offset in ([0,0,0],*[x*.205 for x in (u,-u,v,-v)]):
    p=center+offset;p[2]+=height
    if not air(p):clear=False;break
   if not clear:break
  if clear:cache[key]=center;return center
 cache[key]=None;return None
rooms=[np.array(x) for x in survey['donor_room_entries']]
startxy=(rooms[0]-origin)@rotation;endxy=(rooms[1]-origin)@rotation
start=tuple(np.round(startxy[:2]/step).astype(int));goal=tuple(np.round(endxy[:2]/step).astype(int))
startpoint=stand(start,survey['donor_floor']);assert startpoint is not None,('start blocked',start)
start=(*start,round(float(startpoint[2]),2));queue=[(0.,0.,start)];cost={start:0.};parent={};points={start:startpoint};count=0
while queue:
 _,g,key=heapq.heappop(queue)
 if g!=cost.get(key):continue
 p=points[key];count+=1
 if count%1000==0:print('expanded',count,'at',p,'queue',len(queue),flush=True)
 if math.dist(key[:2],goal)<1.1:
  path=[]
  while True:
   path.append(points[key].tolist())
   if key not in parent:break
   key=parent[key]
  path.reverse();args.output.write_text(json.dumps(path,indent=2)+'\n')
  print('ROUTE',len(path),'distance',sum(math.dist(a,b) for a,b in zip(path,path[1:])),'expanded',count,flush=True);break
 if count>args.maximum_nodes:raise RuntimeError('Search budget')
 for di,dj in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
  ij=(key[0]+di,key[1]+dj)
  if not -10<ij[0]<460 or not -130<ij[1]<130:continue
  q=stand(ij,p[2])
  if q is None:continue
  middle=(p+q)/2
  if any(not air(middle+np.array([0,0,h])) for h in (.12,.64)):continue
  n=(*ij,round(float(q[2]),2));ng=g+float(np.linalg.norm(p-q))
  if ng<cost.get(n,math.inf):
   cost[n]=ng;parent[n]=key;points[n]=q
   heuristic=math.dist(ij,goal)*step
   heapq.heappush(queue,(ng+heuristic,ng,n))
else:
 print('NO_ROUTE',count,'bounds',np.array(list(points.values())).min(axis=0),np.array(list(points.values())).max(axis=0),flush=True)
 raise RuntimeError('No walkable route between donor entries')
