#include "harness.h"
#include <math.h>
#include <string.h>
#define real_vector3d fixture_vector3d
typedef union {struct {float i,j,k;};float values[3];} fixture_vector3d;
typedef struct {real_vector3d n;float d;} real_plane3d;
#define NUMBEROF(a) (sizeof(a)/sizeof((a)[0]))
#define MAXIMUM_COLLISION_USER_STACK_DEPTH 8
#define _collision_user_bipeds 0
static int global_current_collision_user_depth=2,global_current_collision_users[8];
static real_vector3d down_vector={ {0.f,0.f,-1.f} };
static real_vector3d *global_down3d=&down_vector;
struct player_starting_location {real_point3d position;float facing;};
struct location {int cluster_index,leaf_index;};
struct collision_result {int type;real_point3d point;real_plane3d plane;float t;struct location start_location,location;int flags,breakable_surface_index,material_type,surface_index,plane_designator,material_index;};
struct collision_plane {real_point3d point;real_plane3d plane;};
struct collision_feature_list {unsigned long flags;float height,width;};
struct collision_bsp_test_pill_result {float t;real_plane3d plane;int material_index,surface_index,leaf_count,leaf_indices[1];};
struct object_placement_data {real_point3d position;real_vector3d up;};
enum {_collision_result_structure=2,_collision_result_object=3};
enum {_collision_test_back_facing_surfaces_bit=1,_collision_test_objects_machines_bit=15,
 _collision_test_objects_controls_bit=16,_collision_test_objects_bipeds_bit=8,
 _collision_test_objects_vehicles_bit=9,_collision_test_skip_player_bipeds_bit=26,
 _biped_pill_centered_at_origin_bit=0,_biped_flying_bit=1,_collision_test_ignore_invisible_surfaces_bit=3,
 _collision_test_objects_bit=7,_collision_test_structure_bit=5};
#define MAX(a,b) ((a)>(b)?(a):(b))
#define _collision_test_for_player_teleport_flags ((1UL<<5)|(1UL<<3))
#define COOP_MAJORITY_RADIUS 30.f
#define csmemset memset
struct object_datum {struct {real_point3d position,bounding_sphere_center;real_vector3d forward;float bounding_sphere_radius;} object;};
struct biped_datum {int definition_index;};
struct biped_definition {struct {float collision_radius,collision_height_standing;unsigned long flags;} biped;};
struct player_datum {long unit_index;};
struct data_iterator {int datum_index;};
static struct object_datum objects[3];
static struct biped_datum biped;
static struct biped_definition definition;
static int vehicle,collisions=1,probes,object_checks;
static const char *scene;
static void *player_data;
static int iterator_step,spawned,respawns;
static struct player_datum alive={NONE};
static struct {int valid;} players_checkpoint;
static long players_coop_spawn_beside_index=1;
static struct biped_datum *biped_try_and_get(long i){return i==1?&biped:NULL;}
static struct biped_definition *biped_definition_get(long i){(void)i;return &definition;}
static struct object_datum *object_get(long i){return &objects[i];}
static long object_get_ultimate_parent(long i){return vehicle?2:i;}
static float normalize3d(real_vector3d *v){float len=sqrtf(v->i*v->i+v->j*v->j+v->k*v->k);if(len){v->i/=len;v->j/=len;v->k/=len;}return len;}
static int network_coop_player_collisions(void){return collisions;}
static int ground_at(float x,float y,float *z){
 (void)y;*z=0.f;
 if(!strcmp(scene,"void"))return 0;
 if(!strcmp(scene,"cliff")&&x<0.f)return 0;
 if(!strcmp(scene,"footprint")&&x<0.3f&&fabsf(x+0.57f)>0.01f)return 0;
 if(!strcmp(scene,"drop"))*z=-2.f;
 if(!strcmp(scene,"upper"))*z=2.f;
 return 1;
}
static int collision_test_vector(unsigned long flags,const real_point3d *start,const real_vector3d *down,long ignore,struct collision_result *hit){
 float z;(void)ignore;probes++;
 CHECK(flags&FLAG(_collision_test_objects_machines_bit),"elevator support missing");
 CHECK(flags&FLAG(_collision_test_objects_bit),"object collision master flag missing");
 CHECK(!(flags&FLAG(_collision_test_ignore_invisible_surfaces_bit)),"invisible map barriers ignored");
 if(!ground_at(start->x,start->y,&z)||z>start->z||z<start->z+down->k)return 0;
 hit->point=*start;hit->point.z=z;hit->plane.n.k=!strcmp(scene,"slope")?0.4f:1.f;
 hit->type=!strcmp(scene,"elevator")?_collision_result_object:_collision_result_structure;
 return 1;
}
static int collision_test_line(unsigned long flags,const real_point3d *from,const real_point3d *to,long ignore,struct collision_result *hit){
 (void)flags;(void)from;(void)ignore;(void)hit;return !strcmp(scene,"wall")&&to->x<-.2f;
}
/* Real collision_test_pill below receives only BSP data: object flags do not help. */
static void *global_collision_bsp_get(void){return NULL;}
static int collision_cluster_index_from_leaf(int i){return i;}
static int collision_bsp_test_pill(void *bsp,const real_point3d *base,const real_vector3d *height,float radius,float limit,struct collision_bsp_test_pill_result *out){
 (void)bsp;(void)limit;memset(out,0,sizeof(*out));
 return !strcmp(scene,"tunnel")&&base->z+height->k+radius>0.65f;
}
#define REAL_MAX 3.402823466e38F
static void set_real_point3d(real_point3d *p,float x,float y,float z){p->x=x;p->y=y;p->z=z;}
static int collision_get_features_in_sphere(unsigned long flags,const real_point3d *center,float reach,float height,float width,long ignore,struct collision_feature_list *out){
 (void)ignore;
 CHECK(flags&FLAG(_collision_test_objects_bit),"object-aware query disabled");
 CHECK(reach>=height*.5f+width,"capsule broadphase too small");
 CHECK(fabsf(center->z-(.03f+width+height*.5f))<.001f,"wrong capsule query height");
 out->flags=flags;out->height=height;out->width=width;object_checks++;return 1;
}
static int collision_features_test_point(const struct collision_feature_list *features,const real_point3d *base,struct collision_plane *hit){
 (void)hit;
 if(!strcmp(scene,"tunnel")&&base->z+features->height+features->width>0.65f)return 1;
 if(!strcmp(scene,"occupied")&&!(features->flags&FLAG(_collision_test_skip_player_bipeds_bit)))return 1;
 /* Vehicle roof/hood and machine edges can miss the center ray but overlap the capsule. */
 if((!strcmp(scene,"vehicle-overlap")||!strcmp(scene,"scenery-overlap"))&&base->x<.2f)return 1;
 if(!strcmp(scene,"moving-lift"))return 1;
 return 0;
}
static int collision_test_point(unsigned long flags,const real_point3d *p,long ignore){(void)flags;(void)p;(void)ignore;return 0;}
static int collision_features_test_vector(const struct collision_feature_list *f,const real_point3d *p,const real_vector3d *v,struct collision_plane *hit){
 (void)f;(void)p;(void)v;(void)hit;CHECK(0,"zero-distance query tried to move");return 0;
}
static void collision_fix_pill_nudge_collision(unsigned long flags,const real_point3d *p,const real_vector3d *v,long ignore,struct collision_plane *hit){
 (void)flags;(void)p;(void)v;(void)ignore;(void)hit;CHECK(0,"spawn clearance nudged the position");
}
static void scenario_location_from_point(struct location *out,const real_point3d *p){(void)p;out->cluster_index=!strcmp(scene,"bsp")?NONE:0;}
static int player_position_switches_bsp(const real_point3d *p){(void)p;return !strcmp(scene,"loading");}
static float arctangent(float y,float x){return atan2f(y,x);}
static void data_iterator_new(struct data_iterator *i,void *data){(void)i;(void)data;iterator_step=0;}
static struct player_datum *data_iterator_next(struct data_iterator *i){(void)i;return iterator_step++==0&&alive.unit_index!=NONE?&alive:NULL;}
static void player_spawn(long player){(void)player;spawned++;}
static int players_respawn_network_coop(int first){CHECK(first,"new guest took death-only path");respawns++;return 1;}
static int players_coop_use_majority(void){return 0;}
static long player_spawnable_beside(const struct player_datum *p){return p->unit_index;}
static float distance_squared3d(const real_point3d *a,const real_point3d *b){return (a->x-b->x)*(a->x-b->x)+(a->y-b->y)*(a->y-b->y)+(a->z-b->z)*(a->z-b->z);}
/* Only used to run the original v109 function as a local negative control. */
static void point_from_line3d(const real_point3d *p,const real_vector3d *v,float n,real_point3d *out){out->x=p->x+n*v->i;out->y=p->y+n*v->j;out->z=p->z+n*v->k;}
static int scenario_leaf_index_from_point(const real_point3d *p){(void)p;return 0;}
#define COOP_SPAWN_BEHIND_DISTANCE .5f
static struct biped_datum *biped_get(long i){return biped_try_and_get(i);}
#define COLLISION_POINT_FROM_LINE3D point_from_line3d
#include "pill.inc"
#include "fix.inc"
#include "placement.inc"
static int legacy_fix_pill(unsigned long flags,const real_point3d *base,float distance,float height,float radius,long ignore,real_point3d *out){
 real_vector3d vector;
 (void)distance;vector.i=vector.j=0.f;vector.k=height;*out=*base;
 {struct collision_result hit;return !collision_test_pill(flags,base,&vector,radius,ignore,&hit);}
}
#include "coop_spawn_geometry.h"
#include "spawn.inc"
#include "first_spawn.inc"
int main(int argc,char **argv){
 struct player_starting_location out;const struct player_starting_location *found;float z;
 CHECK(argc==2,"case required");scene=argv[1];
 if(!strcmp(scene,"api-contract")){
  real_point3d base={0.f,0.f,.15f},checked;
  unsigned long flags=FLAG(_collision_test_structure_bit)|FLAG(_collision_test_objects_bit)|FLAG(_collision_test_objects_bipeds_bit);
  scene="occupied";
  CHECK(legacy_fix_pill(flags,&base,0.f,.46f,.12f,NONE,&checked),"BSP-only query unexpectedly sees players");
  CHECK(!collision_fix_pill(flags,&base,0.f,.46f,.12f,NONE,&checked),"real fix accepted occupied capsule");
  return 0;
 }
    if(!strcmp(scene,"first")){
        players_coop_spawn_first(2);CHECK(spawned==1&&!respawns,"first host did not use mission start");
        players_checkpoint.valid=1;players_coop_spawn_first(2);CHECK(spawned==1&&!respawns,"late guest used level start during wipe");
        alive.unit_index=1;players_coop_spawn_first(2);CHECK(spawned==1&&respawns==1,"late guest bypassed floor-checked path");return 0;
    }
 definition.biped.collision_radius=.12f;definition.biped.collision_height_standing=.7f;
 if(!strcmp(scene,"centered"))definition.biped.flags=FLAG(_biped_pill_centered_at_origin_bit);
 objects[1].object.forward.i=objects[2].object.forward.i=1.f;
 objects[1].object.bounding_sphere_radius=.3f;objects[2].object.bounding_sphere_radius=1.2f;
 if(!strcmp(scene,"cliff"))objects[1].object.position.x=.08f;
 vehicle=!strcmp(scene,"vehicle");if(!strcmp(scene,"occupied-off")){scene="occupied";collisions=0;}
 found=players_coop_spawn_location(&out);
 if(!strcmp(scene,"void")||!strcmp(scene,"drop")||!strcmp(scene,"upper")||!strcmp(scene,"slope")||
    !strcmp(scene,"tunnel")||!strcmp(scene,"moving-lift")||!strcmp(scene,"bsp")||!strcmp(scene,"loading")||(!strcmp(scene,"occupied")&&collisions))
  CHECK(!found,"unsafe spot accepted in %s",scene);
 else {
  CHECK(found,"no valid floor in %s",scene);
  CHECK(ground_at(out.position.x,out.position.y,&z)&&fabsf(out.position.z-z-.03f)<.001f,"spawn over void or on roof in %s",scene);
  {struct object_placement_data placed;
   placed.position=out.position;placed.up.i=placed.up.j=0.f;placed.up.k=1.f;
   biped_adjust_placement(1,&placed);
   CHECK(fabsf(placed.position.z-(.03f+(definition.biped.flags?definition.biped.collision_radius:0.f)))<.001f,"object creation raised spawn twice");
  }
  if(!strcmp(scene,"vehicle-overlap")||!strcmp(scene,"scenery-overlap"))CHECK(out.position.x>=.2f,"capsule overlaps a live object");
  if(!strcmp(scene,"cliff"))CHECK(out.position.x>=1.1f*.12f,"footprint overhangs cliff");
  if(!strcmp(scene,"wall"))CHECK(out.position.x>=-.2f,"spawn crossed wall");
 }
 CHECK(object_checks>0||!found,"spawn bypassed object clearance");
 CHECK(probes<=144,"placement search is unbounded: %d",probes);
 players_coop_spawn_beside_index=NONE;CHECK(!players_coop_spawn_location(&out),"ordinary spawn was overridden");
 return 0;
}
