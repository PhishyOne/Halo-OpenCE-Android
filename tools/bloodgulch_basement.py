"""Construct a private Blood Gulch / Longest splice from original HEK tags.

This is deliberately a separate custom map. Never overwrite either stock map.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from reclaimer.hek.defs.scnr import scnr_def

from map_splice import (Box, Polygon, read_bsp, render_polygons, collision_polygons,
                        transform, subtract_boxes, keep_solid_fragments,
                        point_leaf, ray_floor, triangulate, unit, polygon_normal, split_t_junctions,
                        limit_collision_edges, discard_isolated_cut_slivers)


def ctf_positions(path):
    scenario = scnr_def.build(filepath=path).data.tagdata
    flags = [np.array(list(f.position)) for f in scenario.netgame_flags.STEPTREE
             if f.type.enum_name == 'ctf_flag']
    if len(flags) != 2:
        raise ValueError('Expected two CTF bases')
    return flags


def interior_openings(tag, polygons, bases, u, v):
    out = []
    for base in bases:
        for a, b in ((0, .9), (0, -.9), (.9, 0), (-.9, 0)):
            p = base[:2] + (a*u+b*v)[:2]
            floor = ray_floor(polygons, *p, top=base[2]+.1)
            if floor is None:
                continue
            corners = [p+(du*u+dv*v)[:2] for du in (-.55,.55) for dv in (-.55,.55)]
            heights = [ray_floor(polygons, *q, top=base[2]+.1) for q in corners]
            if all(h is not None and abs(h-floor)<.002 for h in heights) and all(
                    point_leaf(tag, [*q, floor+.4]) != -1 for q in corners):
                out.append(np.array([*p, floor]))
                break
        else:
            raise ValueError('No clear, flat base-floor opening found')
    return out


def wall_render(poly, shader):
    points = poly.vertices[:, :3]
    normal = polygon_normal(points)
    if poly.flags&4:
        shader=r'levels\test\beavercreek\shaders\beavercreek ladder'
        tangent=unit(np.cross([0.,0.,1.],normal))
    else:tangent = unit(points[1]-points[0])
    binormal = np.cross(normal, tangent)
    # Collision polygons face the carved air by their geometric normal.
    # Halo renders clockwise fronts: reverse the render winding while
    # retaining the inward lighting normals and UV basis.
    return Polygon([np.r_[p, normal, binormal, tangent,
                           np.dot(p, tangent), np.dot(p, binormal)] for p in points][::-1], shader)


def build_geometry(tags, output,playtest=False):
    def file(name, ext):
        return tags/'levels'/'test'/name/(name+'.'+ext)
    blood = read_bsp(file('bloodgulch','scenario_structure_bsp'))
    donor = read_bsp(file('longest','scenario_structure_bsp'))
    a = list(collision_polygons(blood))
    b = list(collision_polygons(donor))
    bases = ctf_positions(file('bloodgulch','scenario'))
    bases.sort(key=lambda p:p[1], reverse=True)
    donor_bases = ctf_positions(file('longest','scenario'))
    donor_bases.sort(key=lambda p:p[0])
    u = unit(bases[1]-bases[0]); u[2] = 0; u=unit(u)
    v = np.array([-u[1],u[0],0.]); w=np.array([0.,0.,1.])
    rotation = np.column_stack((u,v,w))
    middle = (bases[0]+bases[1])/2
    donor_middle = (donor_bases[0]+donor_bases[1])/2
    translation = middle-rotation@donor_middle
    translation[2] = -1.5-donor.data.tagdata.world_bounds_z[1]
    openings = interior_openings(blood,a,bases,u,v)
    rooms = [rotation@q+translation for q in donor_bases]
    floor = ray_floor(b, *donor_bases[0][:2], top=donor_bases[0][2]+.1)+translation[2]
    boxes=[]
    for i,(opening,room) in enumerate(zip(openings,rooms)):
        bottom, top = floor-.0002, opening[2]+.07
        boxes.append(Box(f'{i}_shaft', [*opening[:2],(bottom+top)/2],
                         np.array([u,v,w]), np.array([.55,.55,(top-bottom)/2]),3))
        start=np.array([*opening[:2],0.]); end=np.array([*room[:2],0.])
        forward=unit(end-start); side=np.array([-forward[1],forward[0],0.])
        center=(start+end)/2; center[2]=floor+.5099
        boxes.append(Box(f'{i}_access',[*center], np.array([forward,side,w]),
                         np.array([np.linalg.norm(end-start)/2+.5,.5,.51])))
    ramp_entries=[]
    if playtest:
        # Enter each donor room through its outer wall, perpendicular to that
        # wall. Ending the ramp exactly on its floor edge avoids an artificial
        # drop that a human can step over but the AI floor graph cannot join.
        donor_floor=floor-translation[2]
        for i,(opening,room,local_room) in enumerate(zip(openings,rooms,donor_bases)):
            direction=1 if i==0 else -1
            inside=np.array([local_room[0],local_room[1],donor_floor+.35])
            if point_leaf(donor,inside)==-1:raise ValueError('Donor room is not empty')
            distance=.25
            while distance<12:
                outside=inside-np.array([direction*distance,0.,0.])
                if point_leaf(donor,outside)==-1:break
                distance+=.25
            else:raise ValueError('No outer room wall found')
            near,far=0.,distance
            for _ in range(36):
                middle=(near+far)/2
                test=inside-np.array([direction*middle,0.,0.])
                if point_leaf(donor,test)==-1:far=middle
                else:near=middle
            local_end=inside-np.array([direction*(near+far)/2,0.,0.]);local_end[2]=donor_floor
            outer_end=rotation@local_end+translation
            # The room has a 0.1-unit-high ledge extending outside its
            # head-height wall. End the slope at the foot-level boundary,
            # then carve a level landing through the ledge into the room.
            foot=np.array([local_room[0],local_room[1],donor_floor+.02])
            near,far=0.,12.
            if point_leaf(donor,foot-[direction*far,0.,0.])!=-1:
                raise ValueError('No foot-level outer room wall')
            for _ in range(36):
                middle=(near+far)/2
                if point_leaf(donor,foot-[direction*middle,0.,0.])==-1:far=middle
                else:near=middle
            local_end=foot-np.array([direction*(near+far)/2,0.,0.])
            local_end[2]=donor_floor-.0001
            end=rotation@local_end+translation
            nominal=direction*np.dot(outer_end-opening,u)
            for extra in (0.,4.,-4.,8.,-8.,12.):
                distance=nominal+extra
                if distance<5:continue
                start=outer_end-direction*distance*u
                height=ray_floor(a,*start[:2],top=opening[2]+4.)
                if height is None or height>opening[2]+.9:continue
                start[2]=height
                if all(point_leaf(blood,start+offset+[0,0,.7])!=-1
                       for offset in (np.zeros(3),.3*u,-.3*u,.3*v,-.3*v)):break
            else:raise ValueError('No clear ramp entrance near a base')
            forward=unit(end-start);side=unit(np.cross([0.,0.,1.],forward));up=unit(np.cross(forward,side))
            if up[2]<.8:raise ValueError('Ramp is too steep for normal pathfinding')
            center=(start+end)/2-forward*.225+up*.6
            boxes.append(Box(f'{i}_walk_in',center,np.array([forward,side,up]),
                             np.array([np.linalg.norm(end-start)/2+.225,.4,.6])))
            boxes.append(Box(f'{i}_landing',end+direction*.5975*u+[0.,0.,.5999],
                             np.array([direction*u,direction*v,w]),np.array([.6025,.42,.6])))
            ramp_entries.append(start)
    b_transformed = list(transform(b,rotation,translation))
    plane_offset=len(blood.data.tagdata.collision_bsp.STEPTREE[0].planes.STEPTREE)
    material_offset=len(blood.data.tagdata.collision_materials.STEPTREE)
    for p in b_transformed:
        p.plane=(p.plane&0x7fffffff)+plane_offset | (p.plane&0x80000000)
        if p.plane>=2**31:p.plane-=2**32
        if p.material>=0:p.material+=material_offset
    render=list(render_polygons(blood))+list(transform(render_polygons(donor),rotation,translation))
    render=subtract_boxes(render,boxes)
    collision=subtract_boxes(a+b_transformed,boxes)
    wall_shader=r'levels\b30\shaders\metal plate floor'
    wall_material=next(i for i,m in enumerate(donor.data.tagdata.collision_materials.STEPTREE)
                       if m.shader.filepath==wall_shader)+material_offset
    # Preserve the exact classifier plane before clipping/welding. Nearby
    # parallel floor planes can be closer than the endpoint weld tolerance;
    # choosing a plane from the final vertex positions loses that identity.
    from splice_bsp import AirTree,signed,LEAF
    catalog=AirTree(blood,donor,rotation,translation)
    for i,box in enumerate(boxes):
        plane_ids=catalog.register_box_planes(box)
        walls=list(box.polygons(wall_material))
        for wall,plane_id in zip(walls,plane_ids):
            wall.plane=signed(plane_id | LEAF)  # walls face into carved air
        walls=[part for p in walls for part in keep_solid_fragments(p,blood)]
        walls=[part for p in walls for part in keep_solid_fragments(p,donor,rotation,translation)]
        walls=subtract_boxes(walls,boxes[:i]+boxes[i+1:])
        collision.extend(walls)
        render.extend(wall_render(p,wall_shader) for p in walls)
    render=list(triangulate(render))
    collision=discard_isolated_cut_slivers(limit_collision_edges(split_t_junctions(collision)))
    source = {}
    for name in ('bloodgulch','longest'):
        p=file(name,'scenario_structure_bsp')
        source[name]={'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    survey = {'source':source,'units':'Halo world units; 1 unit = 3.048 m',
              'profile':'playtest' if playtest else 'prototype',
              'rotation':rotation.tolist(),'translation':translation.tolist(),
              'base_separation_m':float(np.linalg.norm(bases[1]-bases[0])*3.048),
              'openings':[p.tolist() for p in openings],
              'donor_room_entries':[p.tolist() for p in rooms],
              'donor_floor':float(floor),'donor_roof':-1.5,
              'ramp_entries':[p.tolist() for p in ramp_entries],
              'boxes':[dict(name=b.name,center=b.center.tolist(),axes=b.axes.tolist(),
                            half=b.half.tolist(),ladder_face=b.ladder_face) for b in boxes],
              'render_triangles':len(render),'collision_polygons':len(collision),
              'playable_cache_verified':False}
    output.mkdir(parents=True,exist_ok=True)
    (output/'survey.json').write_text(json.dumps(survey,indent=2)+'\n')
    np.savez_compressed(output/'geometry.npz',
                        render=np.array([p.vertices for p in render]),
                        shaders=np.array([p.material for p in render]),
                        collision=np.concatenate([p.vertices for p in collision]),
                        collision_lengths=np.array([len(p.vertices) for p in collision]),
                        collision_material=np.array([p.material for p in collision]),
                        collision_flags=np.array([p.flags for p in collision]),
                        collision_planes=np.array([p.plane for p in collision]))
    return blood,donor,render,collision,boxes,survey


def load_geometry(tags,output):
    survey=json.loads((output/'survey.json').read_text())
    sources=[]
    for name in ('bloodgulch','longest'):
        path=tags/'levels/test'/name/(name+'.scenario_structure_bsp')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=survey['source'][name]['sha256']:
            raise ValueError('Source geometry changed; regenerate the splice')
        sources.append(read_bsp(path))
    with np.load(output/'geometry.npz',allow_pickle=False) as data:
        render=list(triangulate(Polygon(v,str(s)) for v,s in zip(data['render'],data['shaders'])))
        collision=[];offset=0
        for length,material,flags,plane in zip(data['collision_lengths'],data['collision_material'],data['collision_flags'],data['collision_planes']):
            collision.append(Polygon(data['collision'][offset:offset+length],int(material),int(flags),int(plane)))
            offset+=length
        if offset!=len(data['collision']):raise ValueError('Invalid geometry cache')
    collision=limit_collision_edges(collision)
    survey['collision_polygons']=len(collision)
    boxes=[Box(**item) for item in survey['boxes']]
    return *sources,render,collision,boxes,survey


def write_open_fonts(tags,output):
    """Replace input font pixels with the port's licensed Overpass font."""
    from PIL import Image,ImageDraw,ImageFont
    from reclaimer.hek.defs.font import font_def
    font_path=Path(__file__).resolve().parents[1]/'port/assets/fonts/Overpass-750.ttf'
    for source in tags.rglob('*.font'):
        original=font_def.build(filepath=source).data.tagdata
        size=max(8,min(48,original.ascending_height+original.decending_height))
        face=ImageFont.truetype(str(font_path),size)
        tag=font_def.build();data=tag.data.tagdata
        data.ascending_height,data.decending_height=face.getmetrics()
        data.leading_height=original.leading_height
        pixels=bytearray()
        for code in sorted({c.character for c in original.characters.STEPTREE}|set(range(32,127))):
            text=chr(code);left,top,right,bottom=face.getbbox(text,anchor='ls')
            width,height=max(0,right-left),max(0,bottom-top)
            data.characters.STEPTREE.append();c=data.characters.STEPTREE[-1]
            c.character=code;c.character_width=round(face.getlength(text))
            c.bitmap_width=width;c.bitmap_height=height
            c.bitmap_origin_x=left;c.bitmap_origin_y=-top
            c.hardware_character_index=-1;c.pixels_offset=len(pixels)
            if width and height:
                image=Image.new('L',(width,height))
                ImageDraw.Draw(image).text((-left,-top),text,font=face,fill=255,anchor='ls')
                pixels.extend(image.tobytes())
        data.pixels.data=bytes(pixels)
        target=output/source.relative_to(tags);target.parent.mkdir(parents=True,exist_ok=True)
        tag.serialize(filepath=target,temp=False,backup=False)


def write_route_fixture(scenario,survey,path):
    """Use the identical BSP, with Slayer starts beside the first opening."""
    starts=scenario.data.tagdata.player_starting_locations.STEPTREE
    candidates=[p for p in starts if p.type_0.enum_name=='all_games_except_ctf_and_race']
    if not candidates:raise ValueError('No universal multiplayer spawn template')
    template=copy.deepcopy(candidates[0])
    del starts[:]
    rotation=np.array(survey['rotation']);u,v=rotation[:,0],rotation[:,1]
    for side in (-.3,-.1,.1,.3):
        p=copy.deepcopy(template)
        p.position[:]=np.array(survey['openings'][0])+.85*u+side*v
        p.position.z+=.05;p.facing=float(np.arctan2(-u[1],-u[0])%(2*np.pi))
        starts.append(p)
    scenario.serialize(filepath=path,temp=False,backup=False)


def write_compatible_hud(tags,output):
    """Normalize the restored tag's unsupported 1024 sprite budget metadata.

    The compiled image and sprite rectangles are retained byte for byte. This
    is the same private override required by the initial prototype compiler.
    """
    from reclaimer.hek.defs.bitm import bitm_def
    relative=Path('ui/hud/bitmaps/combined/hud_ammo_meters.bitmap')
    tag=bitm_def.build(filepath=tags/relative)
    if tag.data.tagdata.sprite_processing.sprite_budget_size.data==5:
        tag.data.tagdata.sprite_processing.sprite_budget_size.data=4
    target=output/relative;target.parent.mkdir(parents=True,exist_ok=True)
    tag.serialize(filepath=target,temp=False,backup=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tags',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--build-tag',action='store_true')
    parser.add_argument('--reuse-geometry',action='store_true')
    parser.add_argument('--route-fixture',action='store_true')
    parser.add_argument('--playtest',action='store_true')
    args=parser.parse_args()
    result=load_geometry(args.tags,args.output) if args.reuse_geometry else build_geometry(args.tags,args.output,args.playtest)
    if args.reuse_geometry and args.playtest and result[-1].get('profile')!='playtest':
        raise ValueError('Cached geometry does not contain the walk-in ramps')
    if args.build_tag:
        from splice_bsp import fill_bsp
        blood,donor,render,collision,boxes,survey=result
        tree,status=fill_bsp(*result)
        from bsp_render_check import check
        status['render_bounds']=check(blood)
        output=args.output/'tags'/'levels'/'bloodgulch_basement'
        output.mkdir(parents=True,exist_ok=True)
        blood.serialize(filepath=output/'bloodgulch_basement.scenario_structure_bsp',temp=False,backup=False)
        scenario=scnr_def.build(filepath=args.tags/'levels/test/bloodgulch/bloodgulch.scenario')
        scenario.data.tagdata.structure_bsps.STEPTREE[0].structure_bsp.filepath=r'levels\bloodgulch_basement\bloodgulch_basement'
        if survey.get('profile')=='playtest':
            from basement_objectives import configure
            donor_scenario=scnr_def.build(filepath=args.tags/'levels/test/longest/longest.scenario')
            configure(scenario,donor_scenario,collision,tree,survey)
        scenario.serialize(filepath=output/'bloodgulch_basement.scenario',temp=False,backup=False)
        if args.route_fixture:
            write_route_fixture(scenario,survey,output/'bloodgulch_basement_route.scenario')
        write_open_fonts(args.tags,args.output/'tags')
        write_compatible_hud(args.tags,args.output/'tags')
        survey['compiled_tag']=status
        (args.output/'survey.json').write_text(json.dumps(survey,indent=2)+'\n')
    print(json.dumps(result[-1],indent=2))
