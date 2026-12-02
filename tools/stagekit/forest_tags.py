"""Private stock-tree meshes batched into the fixture's existing collision groups.

Near geometry keeps stock vertices, UVs and materials in their static bind pose.
Far geometry uses transparent renders of those same trees. No game data lives
in this module or the public repository.
"""
import copy
import json
import math
import hashlib
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image
from reclaimer.hek.defs.bitm import bitm_def
from reclaimer.hek.defs.mod2 import mod2_def
from reclaimer.hek.defs.scen import scen_def
from reclaimer.hek.defs.soso import soso_def

UNIT=3.048
TREE_TAGS={'pine':r'scenery\trees\tree_pine\tree_pine',
           'leafy':r'scenery\trees\tree_leafy\tree_leafy'}


def tag_path(root,name):
    return root.joinpath(*name.split('\\'))


def triangles(part):
    indices=[i for row in part.triangles.STEPTREE for i in row]
    for k in range(len(indices)-2):
        tri=indices[k:k+3]
        if min(tri)<0 or len(set(tri))!=3:continue
        if k%2:tri[0],tri[1]=tri[1],tri[0]
        yield tri


def strip_triangle(strip,tri):
    if strip:
        strip.extend((strip[-1],tri[0]))
        if len(strip)%2:strip.append(tri[0])
    strip.extend(tri)


def write_bitmap(root,name,image):
    tag=bitm_def.build();data=tag.data.tagdata
    data.sequences.STEPTREE.append();sequence=data.sequences.STEPTREE[0]
    sequence.first_bitmap_index=0;sequence.bitmap_count=1
    data.bitmaps.STEPTREE.append();bitmap=data.bitmaps.STEPTREE[0]
    bitmap.width,bitmap.height=image.size;bitmap.depth=1
    bitmap.type.set_to('texture_2d');bitmap.format.set_to('a8r8g8b8')
    bitmap.flags.power_of_2_dim=True;pixels=bytearray();count=0
    while True:
        pixels.extend(image.tobytes('raw','BGRA'))
        if image.size==(1,1):break
        image=image.resize((max(1,image.width//2),max(1,image.height//2)),Image.Resampling.BOX);count+=1
    bitmap.mipmaps=count;data.processed_pixel_data.data=bytes(pixels)
    path=tag_path(root,name+'.bitmap');path.parent.mkdir(parents=True,exist_ok=True)
    tag.serialize(filepath=path,temp=False,backup=False)


def sprites(stock,authored,folder):
    info=json.loads((folder/'sprites.json').read_text())
    for kind in TREE_TAGS:
        name=r'orchard\forest_'+kind
        write_bitmap(authored,name,Image.open(folder/(kind+'.png')).convert('RGBA'))
        template=tag_path(stock,r'scenery\trees\tree_pine\shaders\pine_bough.shader_model')
        tag=soso_def.build(filepath=template);data=tag.data.tagdata.soso_attrs
        data.maps.diffuse_map.filepath=name
        data.maps.detail_map.filepath='';data.maps.multipurpose_map.filepath=''
        data.model_shader.translucency=0
        tag.serialize(filepath=tag_path(authored,name+'.shader_model'),temp=False,backup=False)
    return info


def make_part(geometry,shader,vertices,strips):
    geometry.parts.STEPTREE.append();part=geometry.parts.STEPTREE[-1]
    part.shader_index=shader;part.centroid_primary_node=0;part.centroid_secondary_node=-1
    part.centroid_primary_weight=1;part.centroid_secondary_weight=0
    for row in vertices:
        part.uncompressed_vertices.STEPTREE.append()
        part.uncompressed_vertices.STEPTREE[-1][:]=row
    while len(strips)%3:strips.append(strips[-1])
    for i in range(0,len(strips),3):
        part.triangles.STEPTREE.append();part.triangles.STEPTREE[-1][:]=strips[i:i+3]


def cache_key(stock,name,origin,trees,info):
    digest=hashlib.sha256(json.dumps([1,name,origin,trees,info],sort_keys=True).encode())
    for path in TREE_TAGS.values():digest.update(tag_path(stock,path+'.gbxmodel').read_bytes())
    return digest.hexdigest()


def model(stock,authored,name,origin,trees,originals,info,cache=None):
    path=tag_path(authored,name+'.gbxmodel')
    cached=cache/(cache_key(stock,name,origin,trees,info)+'.gbxmodel') if cache else None
    if cached and cached.is_file():
        shutil.copy2(cached,path);return
    template=tag_path(authored,r'orchard\collision_roots.gbxmodel')
    tag=mod2_def.build(filepath=template);data=tag.data.tagdata
    del data.geometries.STEPTREE[:];del data.regions.STEPTREE[:];del data.shaders.STEPTREE[:]
    data.flags.data=0
    # Native geometry indices run from super-low to super-high. HEK stores
    # the named cutoffs in reverse order; Invader performs that conversion.
    for field,value in [('superhigh_lod_cutoff',400),('high_lod_cutoff',350),
                        ('medium_lod_cutoff',320),('low_lod_cutoff',30),('superlow_lod_cutoff',1)]:
        setattr(data,field,value)
    shaders={}
    def shader(path,kind='shader_model'):
        key=path,kind
        if key not in shaders:
            shaders[key]=len(shaders);data.shaders.STEPTREE.append()
            ref=data.shaders.STEPTREE[-1].shader;ref.tag_class.set_to(kind);ref.filepath=path
        return shaders[key]
    # Two geometries: full native meshes nearby, crossed tree renders at distance.
    for level in ('far','near'):
        data.geometries.STEPTREE.append();geo=data.geometries.STEPTREE[-1]
        batches={}
        def batch(index,needed):
            entry=batches.get(index)
            if entry is None or len(entry[0])+needed>30000:
                if entry is not None:make_part(geo,index,*entry)
                entry=([],[]);batches[index]=entry
            return entry
        for kind,x,y,z,yaw in trees:
            angle=math.radians(yaw);c,s=math.cos(angle),math.sin(angle)
            offset=[(v-o)/UNIT for v,o in zip((x,y,z),origin)]
            if level=='near':
                src=originals[kind]
                # Both stock pine and leafy trees use one fixed permutation.
                indices={p.superhigh_geometry_block for r in src.regions.STEPTREE for p in r.permutations.STEPTREE[:1]}
                for gi in sorted(indices):
                    for part in src.geometries.STEPTREE[gi].parts.STEPTREE:
                        ref=src.shaders.STEPTREE[part.shader_index].shader
                        index=shader(ref.filepath,ref.tag_class.enum_name)
                        vs,strip=batch(index,len(part.uncompressed_vertices.STEPTREE));first=len(vs)
                        for vertex in part.uncompressed_vertices.STEPTREE:
                            row=list(vertex)
                            for i in (0,3,6,9):row[i],row[i+1]=row[i]*c-row[i+1]*s,row[i]*s+row[i+1]*c
                            for i in range(3):row[i]+=offset[i]
                            row[14:18]=[0,-1,1.,0.];vs.append(row)
                        for tri in triangles(part):strip_triangle(strip,[first+i for i in tri])
            else:
                index=shader(r'orchard\forest_'+kind);vs,strip=batch(index,8)
                span=info[kind]['span_m']/UNIT;mid=info[kind]['center_m'][2]/UNIT
                for a in (angle,angle+math.pi/2):
                    dx,dy=math.cos(a)*span/2,math.sin(a)*span/2;first=len(vs)
                    for X,Y,Z,u,v in [(-dx,-dy,mid-span/2,0,1),(dx,dy,mid-span/2,1,1),
                                        (dx,dy,mid+span/2,1,0),(-dx,-dy,mid+span/2,0,0)]:
                        vs.append([X+offset[0],Y+offset[1],Z+offset[2],0,-1,0,0,0,1,1,0,0,u,v,0,-1,1.,0.])
                    strip_triangle(strip,[first,first+1,first+2]);strip_triangle(strip,[first,first+2,first+3])
        for index,(vs,strip) in batches.items():
            if vs:make_part(geo,index,vs,strip)
    data.regions.STEPTREE.append();region=data.regions.STEPTREE[0];region.name='box'
    region.permutations.STEPTREE.append();permutation=region.permutations.STEPTREE[0];permutation.name='default'
    for lod in ('superlow','low'):setattr(permutation,lod+'_geometry_block',0)
    for lod in ('medium','high','superhigh'):setattr(permutation,lod+'_geometry_block',1)
    tag.serialize(filepath=path,temp=False,backup=False)
    if cached:shutil.copy2(path,cached)


def prepare(stock,authored,sprite_folder):
    import island_frontier,orchard
    scene=island_frontier.build();info=sprites(stock,authored,sprite_folder)
    cache=sprite_folder/'cache';cache.mkdir(exist_ok=True)
    originals={k:mod2_def.build(filepath=tag_path(stock,v+'.gbxmodel')).data.tagdata for k,v in TREE_TAGS.items()}
    # Collision groups come from the same survey and ordering as the C fixture.
    by_box={}
    for tree in scene.forest:
        kind,x,y,z,yaw=tree;r=.45 if kind=='pine' else .65
        by_box[(x-r,y-r,z,r*2,r*2,3.5)]=tree
    used=0
    for index,(origin,boxes) in enumerate(orchard.collision_groups(scene,64)):
        trees=[by_box[box] for box in boxes if box in by_box]
        if not trees:continue
        name=r'orchard\forest_'+str(index)
        model(stock,authored,name,origin,trees,originals,info,cache)
        path=tag_path(authored,r'orchard\region_'+str(index)+'.scenery')
        tag=scen_def.build(filepath=path);data=tag.data.tagdata.obje_attrs
        data.model.filepath=name;data.bounding_radius+=40/UNIT;data.render_bounding_radius=data.bounding_radius
        tag.serialize(filepath=path,temp=False,backup=False);used+=len(trees)
        print('Forest group',index,'trees',len(trees),flush=True)
    if used!=len(scene.forest):raise ValueError('Forest/collision group mismatch')
