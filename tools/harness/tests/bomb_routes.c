/* Production geometry helpers, collision and search outcomes are supplied
 * by this fixture. The engine's four-step path buffer need not hold an
 * entire successful search: rejecting that made distant sites disappear. */
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
typedef int boolean;
typedef float real;
typedef struct {float x,y,z;} real_point3d;
#define TRUE 1
#define FALSE 0
#define NONE -1
#define BOTS_PATH_RADIUS .25f
#define BOTS_PI 3.14159265f
#define REAL_MAX 3.402823466e38F
#define csmemset memset
struct path_input {long ignore_target_object_index;};
struct path_state {void *structure;int node_count;};
struct path_result {int valid,step_count,steps_finish_path;};
static struct {int map_ready,roam_point_count;struct path_state *search;real_point3d roam_points[8];} bots_globals;
static int missing_surface,missing_node,empty_search,prepared;
static void *source;
static struct {void *source;int structure;} bots_paths;
static void bots_prepare_map(void) {bots_globals.map_ready=1;prepared++;}
static long bots_surface_below(real_point3d const *p,real_point3d *g) {*g=*p;g->z=0;return missing_surface?NONE:(long)p->x;}
static long bots_object_at(real_point3d const *p) {(void)p;return NONE;}
static void path_input_new(struct path_input *p,float radius,int ignore,long unit) {(void)p;assert(radius==.25f&&!ignore&&unit==NONE);}
static void path_input_set_start(struct path_input *p,real_point3d *point,long first) {(void)p;assert(point->z==0&&first==(long)point->x);}
static void path_state_new(struct path_input *p,struct path_state *s,void *debug) {(void)p;(void)debug;s->node_count=empty_search?0:1;s->structure=source;}
static int bots_paths_copy(void) {return TRUE;}
static void path_state_destination(struct path_state *s,real_point3d *g,long last,float radius) {(void)s;assert(g->z==0&&last==(long)g->x&&radius==1000);}
static void path_state_find(struct path_state *s) {(void)s;}
static long path_node_from_hash_table(struct path_state *s,long last) {(void)s;(void)last;return missing_node?NONE:0;}
/* No path_state_build_path stub: map-location validation must not enter
 * obstacle avoidance, which requires a live source unit. */
#include "bomb_routes.inc"
int main(void) {
    real_point3d a={1,0,2},b={2,0,2},ground,center={0,0,0},point;
    assert(bots_objective_route(&a,&b,&ground)&&ground.z==0&&prepared==1);
    assert(bots_objective_route(&a,&b,&ground)&&prepared==1);
    missing_surface=1;assert(!bots_objective_route(&a,&b,&ground));missing_surface=0;
    missing_node=1;assert(!bots_objective_route(&a,&b,&ground));
    assert(bots_objective_search(&a,&b,&ground,FALSE));missing_node=0;
    empty_search=1;assert(!bots_objective_route(&a,&b,&ground));empty_search=0;
    assert(!bots_objective_cover(&center,0,&point));
    bots_globals.roam_point_count=4;
    bots_globals.roam_points[0]=(real_point3d){5,0,0};
    bots_globals.roam_points[1]=(real_point3d){-5,0,0};
    bots_globals.roam_points[2]=(real_point3d){1,0,0}; /* no blocking the planter */
    bots_globals.roam_points[3]=(real_point3d){5,0,8}; /* wrong floor */
    assert(bots_objective_cover(&center,0,&point)&&point.x==5);
    assert(bots_objective_cover(&center,4,&point)&&point.x==-5);
    {
        real_point3d a_site={0,0,0},b_site={0,12,0},enemy={40,0,0},from={0,0,0},previous;
        bots_globals.roam_points[0]=(real_point3d){5,0,0};
        bots_globals.roam_points[1]=(real_point3d){8,8,0};
        bots_globals.roam_points[2]=(real_point3d){1,0,0};
        bots_globals.roam_points[3]=(real_point3d){38,0,0};
        assert(bots_objective_patrol(&a_site,&b_site,&enemy,&from,NULL,0,&point)&&point.x==5);
        previous=point;
        assert(bots_objective_patrol(&a_site,&b_site,&enemy,&from,&previous,0,&point)&&point.x==8);
        assert(bots_objective_patrol(&a_site,&b_site,&enemy,&from,NULL,1,&point)&&point.x==8);
        missing_node=1;assert(!bots_objective_patrol(&a_site,&b_site,&enemy,&from,NULL,0,&point));missing_node=0;
        bots_globals.roam_point_count=0;assert(!bots_objective_patrol(&a_site,&b_site,&enemy,&from,NULL,0,&point));
    }
    free(bots_globals.search);
    puts("PASS production objective routes and cover selection");return 0;
}
