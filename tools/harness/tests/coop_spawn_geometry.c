#include "harness.h"
#include <math.h>
#include <string.h>
struct player_starting_location {real_point3d position;float facing;};
struct location {int cluster_index;};
struct collision_result {int type;real_point3d point;struct {real_vector3d n;} plane;};
enum {_collision_result_structure=2,_collision_result_object=3};
enum {_collision_test_back_facing_surfaces_bit=1,_collision_test_objects_machines_bit=15,
 _collision_test_objects_controls_bit=16,_collision_test_objects_bipeds_bit=8,
 _collision_test_objects_vehicles_bit=9,_collision_test_skip_player_bipeds_bit=26,
 _biped_pill_centered_at_origin_bit=0,_collision_test_ignore_invisible_surfaces_bit=3};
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
static int vehicle,collisions=1,probes;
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
 CHECK(!(flags&FLAG(_collision_test_ignore_invisible_surfaces_bit)),"invisible map barriers ignored");
 if(!ground_at(start->x,start->y,&z)||z>start->z||z<start->z+down->k)return 0;
 hit->point=*start;hit->point.z=z;hit->plane.n.k=!strcmp(scene,"slope")?0.4f:1.f;
 hit->type=!strcmp(scene,"elevator")?_collision_result_object:_collision_result_structure;
 return 1;
}
static int collision_test_line(unsigned long flags,const real_point3d *from,const real_point3d *to,long ignore,struct collision_result *hit){
 (void)flags;(void)from;(void)ignore;(void)hit;return !strcmp(scene,"wall")&&to->x<-.2f;
}
static int collision_test_pill(unsigned long flags,const real_point3d *base,const real_vector3d *height,float radius,long ignore,struct collision_result *hit){
 (void)ignore;(void)hit;
 if(!strcmp(scene,"tunnel")&&base->z+height->k+radius>0.65f)return 1;
 if(!strcmp(scene,"occupied")&&!(flags&FLAG(_collision_test_skip_player_bipeds_bit)))return 1;
 return 0;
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
#include "coop_spawn_geometry.h"
#include "spawn.inc"
#include "first_spawn.inc"
int main(int argc,char **argv){
 struct player_starting_location out;const struct player_starting_location *found;float z;
 CHECK(argc==2,"case required");scene=argv[1];
    if(!strcmp(scene,"first")){
        players_coop_spawn_first(2);CHECK(spawned==1&&!respawns,"first host did not use mission start");
        players_checkpoint.valid=1;players_coop_spawn_first(2);CHECK(spawned==1&&!respawns,"late guest used level start during wipe");
        alive.unit_index=1;players_coop_spawn_first(2);CHECK(spawned==1&&respawns==1,"late guest bypassed floor-checked path");return 0;
    }
 definition.biped.collision_radius=.12f;definition.biped.collision_height_standing=.7f;
 objects[1].object.forward.i=objects[2].object.forward.i=1.f;
 objects[1].object.bounding_sphere_radius=.3f;objects[2].object.bounding_sphere_radius=1.2f;
 if(!strcmp(scene,"cliff"))objects[1].object.position.x=.08f;
 vehicle=!strcmp(scene,"vehicle");if(!strcmp(scene,"occupied-off")){scene="occupied";collisions=0;}
 found=players_coop_spawn_location(&out);
 if(!strcmp(scene,"void")||!strcmp(scene,"drop")||!strcmp(scene,"upper")||!strcmp(scene,"slope")||
    !strcmp(scene,"tunnel")||!strcmp(scene,"bsp")||!strcmp(scene,"loading")||(!strcmp(scene,"occupied")&&collisions))
  CHECK(!found,"unsafe spot accepted in %s",scene);
 else {
  CHECK(found,"no valid floor in %s",scene);
  CHECK(ground_at(out.position.x,out.position.y,&z)&&fabsf(out.position.z-z-.03f)<.001f,"spawn over void or on roof in %s",scene);
  if(!strcmp(scene,"cliff"))CHECK(out.position.x>=1.1f*.12f,"footprint overhangs cliff");
  if(!strcmp(scene,"wall"))CHECK(out.position.x>=-.2f,"spawn crossed wall");
 }
 CHECK(probes<=144,"placement search is unbounded: %d",probes);
 players_coop_spawn_beside_index=NONE;CHECK(!players_coop_spawn_location(&out),"ordinary spawn was overridden");
 return 0;
}
