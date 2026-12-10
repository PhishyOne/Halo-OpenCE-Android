"""Place private-map objectives on checked ground, outside shaft openings."""
import copy
from collections import Counter
import numpy as np
from map_splice import triangulate


class Ground:
    def __init__(self,polygons,tree):
        triangles=np.array([p.vertices[:,:3] for p in triangulate(polygons)])
        normal=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
        triangles=triangles[normal[:,2]>.7*np.linalg.norm(normal,axis=1)]
        self.a=triangles[:,0];self.b=triangles[:,1]-self.a;self.c=triangles[:,2]-self.a
        self.det=self.b[:,0]*self.c[:,1]-self.b[:,1]*self.c[:,0];self.tree=tree

    def floor(self,point):
        delta=np.asarray(point)[:2]-self.a[:,:2]
        s=(delta[:,0]*self.c[:,1]-delta[:,1]*self.c[:,0])/self.det
        t=(self.b[:,0]*delta[:,1]-self.b[:,1]*delta[:,0])/self.det
        z=self.a[:,2]+self.b[:,2]*s+self.c[:,2]*t
        valid=(s>=-1e-5)&(t>=-1e-5)&(s+t<=1.00001)&(z<=point[2]+.3)&(z>=point[2]-.7)
        return float(z[valid].max()) if valid.any() else None

    def standing(self,point,radius=.23):
        height=self.floor(point)
        if height is None:return None
        p=np.array([*point[:2],height])
        for z in (.24,.4,.67):
            for x,y in ((0,0),(radius,0),(-radius,0),(0,radius),(0,-radius)):
                if self.tree.point(p+[x,y,z])==-1:return None
        return p

    def flat(self,point,u,v,half=.4):
        center=self.standing(point)
        if center is None:return None
        for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
            p=center+half*(a*u+b*v);height=self.floor(p)
            if height is None or abs(height-center[2])>.04 or self.standing(p,radius=.1) is None:return None
        return center


def configure(scenario,donor_scenario,polygons,tree,survey):
    data=scenario.data.tagdata;ground=Ground(polygons,tree)
    rotation=np.array(survey['rotation']);translation=np.array(survey['translation'])
    u,v=rotation[:,0],rotation[:,1];openings=[np.array(p) for p in survey['openings']]
    flags=data.netgame_flags.STEPTREE;bases=[]
    for flag in flags:
        if flag.type.enum_name!='ctf_flag':continue
        opening=min(openings,key=lambda p:np.linalg.norm(p[:2]-list(flag.position)[:2]))
        for offset in (1.2*u,-1.2*u,1.2*v,-1.2*v,u+v,u-v):
            p=ground.standing(opening+offset)
            if p is not None and abs(p[2]-opening[2])<.1:
                flag.position[:]=p+[0,0,.15];bases.append((flag.team_index,p));break
        else:raise ValueError('No safe CTF stand outside the floor opening')
    if {team for team,_ in bases}!={0,1}:raise ValueError('Expected both CTF teams')

    starts=data.player_starting_locations.STEPTREE;moved=0
    for start in starts:
        p=np.array(list(start.position));hazards=[*openings,*[np.array(x) for x in survey['ramp_entries']]]
        if any(np.linalg.norm(p[:2]-q[:2])<.9 and abs(p[2]-q[2])<.9 for q in hazards):
            candidate=ground.standing(p)
            if candidate is None or abs(candidate[2]-p[2])>.35:
                _,safe=min(bases,key=lambda row:np.linalg.norm(p[:2]-row[1][:2]))
                start.position[:]=safe+[0,0,.05];moved+=1

    safe=[]
    for start in donor_scenario.data.tagdata.player_starting_locations.STEPTREE:
        p=rotation@np.array(list(start.position))+translation;q=ground.flat(p,u,v)
        if q is not None and q[2]<survey['donor_floor']+.8 and all(np.linalg.norm(q-x)>1. for x in safe):safe.append(q)
    if len(safe)<6:raise ValueError('Not enough clear lower-floor objective locations')
    safe.sort(key=lambda p:np.dot(p,u));room_centers=[]
    for room in survey['donor_room_entries']:
        for offset in (np.zeros(3),.7*u,-.7*u,.7*v,-.7*v):
            point=ground.flat(np.array(room)+offset,u,v)
            if point is not None:room_centers.append(point);break
        else:raise ValueError('No safe hill in a donor room')
    midpoint=(room_centers[0]+room_centers[1])/2
    indoor=[min(safe,key=lambda p:np.linalg.norm(p-midpoint)),*room_centers]
    outdoor_ids={0:3,1:4,4:5}
    for i in reversed(range(len(flags))):
        flag=flags[i]
        if flag.type.enum_name=='hill_flag':
            if flag.team_index in outdoor_ids:flag.team_index=outdoor_ids[flag.team_index]
            else:del flags[i]
    for hill,center in enumerate(indoor):
        for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
            flags.append();flag=flags[-1];flag.type.set_to('hill_flag');flag.team_index=hill
            flag.position[:]=center+.4*(a*u+b*v)+[0,0,.03]
        flags.append();flag=flags[-1];flag.type.set_to('oddball_ball_spawn');flag.team_index=0
        flag.position[:]=center+[0,0,.15]
    for flag in flags:
        if flag.type.enum_name=='oddball_ball_spawn':
            p=np.array(list(flag.position))
            if any(np.linalg.norm(p[:2]-q[:2])<.85 and abs(p[2]-q[2])<1 for q in openings):
                _,point=min(bases,key=lambda row:np.linalg.norm(row[1]-p));flag.position[:]=point+[0,0,.15]

    template=copy.deepcopy(next(p for p in starts if p.type_0.enum_name=='all_games_except_ctf_and_race'))
    selected=[safe[i] for i in np.linspace(0,len(safe)-1,8,dtype=int)]
    for index,p in enumerate(selected):
        start=copy.deepcopy(template);start.position[:]=p+[0,0,.05]
        start.type_0.set_to('slayer');start.type_1.set_to('king');start.type_2.set_to('oddball')
        start.team_index=index%2;start.bsp_index=0;starts.append(start)
    equipment=data.netgame_equipments.STEPTREE
    shotgun=copy.deepcopy(next(x for x in equipment if x.item_collection.filepath.endswith('shotgun')))
    for point in room_centers:
        item=copy.deepcopy(shotgun);item.position[:]=point+[0,0,.05];item.spawn_time=30;equipment.append(item)
    survey['objectives']={
        'ctf':{str(team):(p+[0,0,.15]).tolist() for team,p in bases},
        'hill_centers':[p.tolist() for p in indoor],
        'hill_ids':dict(Counter(f.team_index for f in flags if f.type.enum_name=='hill_flag')),
        'oddball_spawns':sum(f.type.enum_name=='oddball_ball_spawn' for f in flags),
        'basement_starts':[p.tolist() for p in selected],'starts_moved':moved,
        'shotguns':[p.tolist() for p in room_centers],
    }
    return survey['objectives']
