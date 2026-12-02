/* Original rural settlement, baked into the world's render BSP. The collision
   scenery instances share a palette entry for every identical solid shape. */
#include "../stagekit.h"
#include "scenario/fog_definitions.h"
#include "shaders/shader_definitions.h"

struct map_point { char const *name; float position[3]; };
struct vehicle_site { char const *kind; float position[3]; float yaw; };
struct cell { float bounds[6]; long count; };
struct paint { char const *name; unsigned long rgb; long count,pixel_first,size,vertex_first,vertex_count; };
struct mesh_cluster { long first_cell, cell_count, first_group, group_count; };
/* structures.c's planar fog prefix; the public header exposes gameplay only. */
struct island_water_fog {
    word flags,pad; real animation_distance; byte unused08[0x50];
    real maximum_density; byte unused5C[4]; real maximum_distance;
    byte unused64[4]; real maximum_depth; byte unused6C[0xC]; real_rgb_color color;
};
typedef char island_fog_color_check[offsetof(struct island_water_fog,color)==0x78?1:-1];
struct ce_vertex { float xyz[3], normal[3], binormal[3], tangent[3], uv[2]; };
#include "orchard_mesh.inc"
struct subcluster { real_rectangle3d bounds; struct tag_block surfaces; };
/* structure_visibility.c's standard 0x40-byte portal. */
struct island_portal {
    short clusters[2]; long plane; real_point3d center; real radius;
    unsigned long flags; long unused[6]; struct tag_block vertices;
};
typedef char island_portal_size_check[sizeof(struct island_portal)==0x40?1:-1];

static long paint_shader(struct paint const *paint)
{
	char name[80];
	void *data;
	struct bitmap_group *bitmap;
	struct bitmap_data *image;
	struct bitmap_group_sequence *sequence;
	struct shader *shader;
	long mip=paint->size,bytes=0;
    unsigned long *swatch;
	long texture, handle;

    while(mip) {bytes+=mip*mip*sizeof(unsigned long);mip>>=1;}
    swatch = cache_bsp_allocate(bytes);
	sprintf(name, "orchard\\%s", paint->name);
	texture = cache_tag_new(FOURCC('b','i','t','m'), NONE, NONE, name, sizeof(*bitmap), &data);
	bitmap = data;
	sequence = cache_block(&bitmap->sequences, 1, sizeof(*sequence));
	sequence->first_bitmap_index = 0;
	sequence->bitmap_count = 1;
	image = cache_block(&bitmap->bitmaps, 1, sizeof(*image));
	image->signature = FOURCC('b','i','t','m');
	image->depth = 1;
    image->width = image->height = (short)paint->size;
    image->mipmap_count = 0;
    for(mip=paint->size;mip>1;mip>>=1)image->mipmap_count++;
	image->format = 11; /* A8R8G8B8, linear texels */
	image->flags = 1;
	image->tag_index = texture;
	image->cache_block_index = NONE;
	image->pixels_offset = cache_bsp_file_offset(swatch);
	image->pixels_size = bytes;
    memcpy(swatch,material_pixels+paint->pixel_first,bytes);
	/* shader_environment and its diffuse base map (tag_schema_render.c). */
	handle = cache_tag_new(FOURCC('s','e','n','v'), FOURCC('s','h','d','r'), NONE, name, 0x344, &data);
	shader = data;
	shader->base.type = 3;
    shader->base.physics.material_type = !strncmp(paint->name, "concrete",8) ? _material_stone : _material_dirt;
	cache_reference((struct tag_reference *)((byte *)data + 0x88), texture);
    if(!strcmp(paint->name,"meadow")) {
        void *detail_data;
        struct bitmap_group *detail;struct bitmap_data *pixels;
        struct bitmap_group_sequence *seq;
        unsigned long *texels=cache_bsp_allocate(sizeof(terrain_detail_pixels));
        long detail_handle=cache_tag_new(FOURCC('b','i','t','m'),NONE,NONE,"orchard\\grass_detail",sizeof(*detail),&detail_data);
        detail=detail_data;seq=cache_block(&detail->sequences,1,sizeof(*seq));seq->bitmap_count=1;
        pixels=cache_block(&detail->bitmaps,1,sizeof(*pixels));pixels->signature=FOURCC('b','i','t','m');
        pixels->width=pixels->height=128;pixels->depth=1;pixels->mipmap_count=7;
        pixels->format=11;pixels->flags=1;pixels->tag_index=detail_handle;pixels->cache_block_index=NONE;
        pixels->pixels_offset=cache_bsp_file_offset(texels);pixels->pixels_size=sizeof(terrain_detail_pixels);
        memcpy(texels,terrain_detail_pixels,sizeof(terrain_detail_pixels));
        *(real *)((byte *)data+0xB4)=4000.f;
        cache_reference((struct tag_reference *)((byte *)data+0xB8),detail_handle);
    }
	return handle;
}

static long portal_plane(struct structure_bsp *bsp, int axis, float edge)
{
    struct collision_bsp *collision = bsp->collision_bsp.address;
    real_plane3d *planes = collision->bsp3d.planes.address;
    long i;
    for(i=0;i<collision->bsp3d.planes.count;i++)
        if(planes[i].n.n[axis]==1.f && fabs(planes[i].d-edge)<.001f &&
            planes[i].n.n[(axis+1)%3]==0.f && planes[i].n.n[(axis+2)%3]==0.f) return i;
    fprintf(stderr,"stagekit: no visibility portal plane at %d %.5f\n",axis,edge);
    exit(1);
}

static void make_visibility(struct structure_bsp *bsp)
{
    struct structure_cluster template = *(struct structure_cluster *)bsp->clusters.address;
    struct structure_cluster *clusters = cache_bsp_block(&bsp->clusters,ORCHARD_CLUSTER_COUNT,sizeof(*clusters));
    struct structure_leaf *leaves = bsp->leaves.address;
    long words=(ORCHARD_CLUSTER_COUNT+31)/32;
    unsigned long *pvs = cache_bsp_allocate(ORCHARD_CLUSTER_COUNT*words*sizeof(*pvs));
    struct island_portal *portals = cache_bsp_block(&bsp->cluster_portals,
        2*ORCHARD_CLUSTER_GRID*(ORCHARD_CLUSTER_GRID-1),sizeof(*portals));
    long i,cell,face_offset=0,portal_count=0;
    float span=(bsp->world_bounds.x1-bsp->world_bounds.x0)/ORCHARD_CLUSTER_GRID;
    for(i=0;i<ORCHARD_CLUSTER_COUNT;i++) {
        struct mesh_cluster const *mesh=&mesh_clusters[i];
        byte *cluster=(byte *)&clusters[i];
        struct subcluster *sub;
        long *groups;
        struct tag_block *links;
        clusters[i]=template;
        /* The river's water plane must not flood distant buried rooms. */
        if(!ground_wet_clusters[i]) clusters[i].fog_reference=NONE;
        *(short *)(cluster+0xA)=NONE; /* no transition to another BSP */
        sub=cache_bsp_block((struct tag_block *)(cluster+0x34),mesh->cell_count,sizeof(*sub));
        groups=cache_bsp_block((struct tag_block *)(cluster+0x44),mesh->group_count,sizeof(*groups));
        memcpy(groups,cluster_groups+mesh->first_group,mesh->group_count*sizeof(*groups));
        for(cell=0;cell<mesh->cell_count;cell++) {
            struct cell const *entry=&cells[mesh->first_cell+cell];
            long axis;
            long *ids=cache_bsp_block(&sub[cell].surfaces,entry->count,sizeof(*ids));
            for(axis=0;axis<6;axis++)sub[cell].bounds.n[axis]=entry->bounds[axis]/3.048f;
            memcpy(ids,cell_faces+face_offset,entry->count*sizeof(*ids));
            face_offset+=entry->count;
        }
        links=(struct tag_block *)(cluster+0x5C);
        cache_bsp_block(links,4,sizeof(short));links->count=0;
        for(cell=0;cell<words;cell++)pvs[i*words+cell]=~0UL;
    }
    for(i=0;i<bsp->leaves.count;i++)leaves[i].cluster_index=ground_leaf_clusters[i];
    bsp->cluster_data.address=pvs;
    bsp->cluster_data.size=ORCHARD_CLUSTER_COUNT*words*sizeof(*pvs);
    bsp->sound_cluster_data.size=ORCHARD_CLUSTER_COUNT*(ORCHARD_CLUSTER_COUNT-1)/2;
    bsp->sound_cluster_data.address=cache_bsp_allocate(bsp->sound_cluster_data.size);
    for(i=0;i<ORCHARD_CLUSTER_COUNT;i++) {
        long axis;
        for(axis=0;axis<2;axis++) {
            long row=i/ORCHARD_CLUSTER_GRID,column=i%ORCHARD_CLUSTER_GRID;
            long a=i,b=axis?i+ORCHARD_CLUSTER_GRID:i+1,k;
            float edge,low,high,z0=bsp->world_bounds.z0,z1=bsp->world_bounds.z1;
            struct island_portal *portal;
            real_point3d *v;
            if((axis?row:column)==ORCHARD_CLUSTER_GRID-1)continue;
            edge=(axis?bsp->world_bounds.y0:bsp->world_bounds.x0)+((axis?row:column)+1)*span;
            low=(axis?bsp->world_bounds.x0:bsp->world_bounds.y0)+(axis?column:row)*span;
            high=low+span;
            portal=&portals[portal_count];portal->clusters[0]=(short)a;portal->clusters[1]=(short)b;
            portal->plane=portal_plane(bsp,(int)axis,edge);
            portal->center.n[axis]=edge;portal->center.n[1-axis]=(low+high)*.5f;portal->center.z=(z0+z1)*.5f;
            portal->radius=(span+z1-z0)*.5f;
            v=cache_bsp_block(&portal->vertices,4,sizeof(*v));
            if(!axis) {
                v[0]=(real_point3d){{edge,low,z0}};v[1]=(real_point3d){{edge,high,z0}};
                v[2]=(real_point3d){{edge,high,z1}};v[3]=(real_point3d){{edge,low,z1}};
            } else {
                v[0]=(real_point3d){{low,edge,z0}};v[1]=(real_point3d){{low,edge,z1}};
                v[2]=(real_point3d){{high,edge,z1}};v[3]=(real_point3d){{high,edge,z0}};
            }
            for(k=0;k<2;k++) {
                struct tag_block *links=(struct tag_block *)((byte *)&clusters[portal->clusters[k]]+0x5C);
                ((short *)links->address)[links->count++]=(short)portal_count;
            }
            portal_count++;
        }
    }
}

static void make_mesh(struct structure_bsp *bsp)
{
	struct structure_lightmap *light = cache_bsp_block(&bsp->lightmaps, 1, sizeof(*light));
	struct structure_material *mat = cache_bsp_block(&light->materials, NUMBEROF(paints), sizeof(*mat));
	struct structure_surface *surfaces = cache_bsp_block(&bsp->surfaces, NUMBEROF(mesh_indices), sizeof(*surfaces));
	struct structure_collision_material *ground_materials = cache_bsp_block(
        &bsp->collision_materials, 2, sizeof(*ground_materials));
	long material, face=0, i;
    make_visibility(bsp);
	light->bitmap_index = NONE;
	bsp->default_lighting.ambient_color.red = bsp->default_lighting.ambient_color.green = bsp->default_lighting.ambient_color.blue = 1;
	for (material=0; material<NUMBEROF(paints); ++material, ++mat) {
		long count = paints[material].count;
		struct ce_vertex *v = cache_bsp_allocate(paints[material].vertex_count*sizeof(*v));
		long shader = paint_shader(&paints[material]);
        cache_reference(&mat->shader, shader);
        if (!strncmp(paints[material].name, "meadow",6) || !strncmp(paints[material].name, "concrete",8)) {
            int stone = !strncmp(paints[material].name, "concrete",8);
            cache_reference(&ground_materials[stone].shader, shader);
            ground_materials[stone].runtime_physics_material_type = stone ? _material_stone : _material_dirt;
        }
		mat->first_surface_index = face;
		mat->surface_count = count;
		mat->breakable_surface_index = NONE;
		mat->lighting = bsp->default_lighting;
		mat->vertices.count = paints[material].vertex_count;
		mat->uncompressed_vertex_data.address = v;
		mat->uncompressed_vertex_data.size = paints[material].vertex_count*sizeof(*v);
        memcpy(v,mesh_vertices+paints[material].vertex_first,mat->uncompressed_vertex_data.size);
		for (i=0; i<count; ++i, ++face) {

			/* The native environment pass culls counterclockwise faces.
			   Keep outward lighting normals and submit clockwise indices. */
			surfaces[face].vertex_indices[0] = mesh_indices[face][0];
			surfaces[face].vertex_indices[1] = mesh_indices[face][2];
			surfaces[face].vertex_indices[2] = mesh_indices[face][1];
		}
	}
}

static void make_ground(struct structure_bsp *bsp)
{
    struct collision_bsp *collision = bsp->collision_bsp.address;
    struct structure_cluster *cluster = bsp->clusters.address;
    struct structure_fog_palette_entry *palette = cache_bsp_block(&bsp->fog_palette, 1, sizeof(*palette));
    struct structure_fog_region *region = cache_bsp_block(&bsp->fog_regions, 1, sizeof(*region));
    struct structure_fog_plane *water = cache_bsp_block(&bsp->fog_planes, 1, sizeof(*water));
    struct fog_definition *fog;
    void *data;
    /* fog_definitions.h exposes only the fields used by gameplay. The full
       on-disk fog root is 0x18C bytes (tag_schema_render.c). */
    long handle = cache_tag_new(FOG_TAG, NONE, NONE, "orchard\\millwater", 0x18C, &data);
    fog = data;
    fog->flags = 1;
    {
        struct island_water_fog *water_fog=data;
        water_fog->maximum_density=.8f;
        water_fog->maximum_distance=20.f;
        water_fog->maximum_depth=3.f;
        water_fog->color=(real_rgb_color){{.15f,.30f,.35f}};
    }
    cache_reference(&palette->fog, handle);
    region->weather_palette_index = NONE;
    water->runtime_material_type = _material_water;
    water->plane.n.k = 1;
    water->plane.d = ORCHARD_WATER_LEVEL;
    cluster->fog_reference = (short)0x8000;
    bsp->world_bounds.z0 = bsp->vehicle_floor = ORCHARD_LOWEST_LEVEL;
    bsp->world_bounds.z1 = bsp->vehicle_ceiling = ORCHARD_CEILING_LEVEL;
    memset(collision, 0, sizeof(*collision));
#define COPY_GROUND(block, rows) memcpy(cache_bsp_block(&collision->block, NUMBEROF(rows), sizeof(rows[0])), rows, sizeof(rows))
    COPY_GROUND(bsp3d.planes, ground_planes);
    COPY_GROUND(bsp3d.nodes, ground_nodes);
    COPY_GROUND(leaves, ground_leaves);
    COPY_GROUND(bsp2d_references, ground_refs);
    COPY_GROUND(surfaces, ground_surfaces);
    COPY_GROUND(edges, ground_edges);
    COPY_GROUND(vertices, ground_vertices);
#undef COPY_GROUND
    /* Visibility assigns each collision leaf to its island section. */
    cache_bsp_block(&bsp->leaves, NUMBEROF(ground_leaves), sizeof(struct structure_leaf));
}

static void crossroads_build(struct stage *stage)
{
	long i, j;
	/* Beside the barn's west wall, looking east towards it. */
	real_point3d start = {{ 11.f/3.048f - 1.25f, -33.f/3.048f, 0 }};
	player_start(stage, &start);
	make_ground(stage->bsp);
	make_mesh(stage->bsp);
	{
		struct scenario_cutscene_flag *flags = cache_block(&stage->scenario->cutscene_flags,
			NUMBEROF(loot_sites)+NUMBEROF(landing_sites)+NUMBEROF(vehicle_sites)+3, sizeof(*flags));
		for (i=0; i<NUMBEROF(loot_sites); ++i) {
			strcpy(flags[i].name, loot_sites[i].name);
			for (j=0; j<3; ++j) flags[i].position.n[j] = loot_sites[i].position[j]/3.048f;
		}
		for (j=0; j<NUMBEROF(landing_sites); ++j, ++i) {
			int axis;
			strcpy(flags[i].name, landing_sites[j].name);
			for (axis=0; axis<3; ++axis) flags[i].position.n[axis] = landing_sites[j].position[axis]/3.048f;
		}
        for (j=0; j<NUMBEROF(vehicle_sites); ++j, ++i) {
            int axis;
            sprintf(flags[i].name, "br_vehicle_%s_%ld", vehicle_sites[j].kind, j);
            for (axis=0; axis<3; ++axis) flags[i].position.n[axis] = vehicle_sites[j].position[axis]/3.048f;
            flags[i].facing.yaw = vehicle_sites[j].yaw;
        }
		strcpy(flags[i].name, "br_poi_orchard_crossing");
		flags[i++].position = (real_point3d){{0, 0, 0}};
		/* Flight altitude and fallback endpoints. The host chooses a crossing at boarding. */
		strcpy(flags[i].name, "echo419_entry");
		flags[i++].position = (real_point3d){{-3900.f/3.048f, -1400.f/3.048f, 500.f/3.048f}};
		strcpy(flags[i].name, "echo419_exit");
		flags[i].position = (real_point3d){{3900.f/3.048f, 1400.f/3.048f, 500.f/3.048f}};
	}
    prop_solid_groups(stage, solid_groups, NUMBEROF(solid_groups), collision_boxes);
    /* Repeatable inspection views use the same world as the playable cache. */
    {
        static struct { char const *name; float x,y,z,yaw,pitch; } const views[] = {
            {"hayfield_air",-2730,-1060,110,.785f,-.48f},
            {"hayfield_ground",-2600,-990,2.7f,1.571f,0},
            {"depot_inside",-2615,-978,-1.4f,0,0},
            {"pillbox_inside",-2651,-889,1.0f,1.571f,0},
            {"east_depot_air",2720,850,120,.785f,-.48f},
            {"orchard_air",-155,-160,130,.785f,-.48f},
            {"millworks_air",380,-180,130,.785f,-.48f}
        };
        struct scenario_cutscene_camera_point *points=cache_block(&stage->scenario->cutscene_camera_points,
            NUMBEROF(views),sizeof(*points));
        for(i=0;i<NUMBEROF(views);i++) {
            strcpy(points[i].name,views[i].name);
            points[i].position=(real_point3d){{views[i].x/3.048f,views[i].y/3.048f,views[i].z/3.048f}};
            points[i].orientation.yaw=views[i].yaw;
            points[i].orientation.pitch=views[i].pitch;
            points[i].field_of_view=DEGREES_TO_RADIANS(75.f);
        }
    }
}

struct stagekit_scenario const scenario_royale_crossroads = {
	"royale_crossroads", "Halo Royale: Orchard Crossing",
	crossroads_build, ROYALE_HALF_WIDTH, 0x1200000 };
