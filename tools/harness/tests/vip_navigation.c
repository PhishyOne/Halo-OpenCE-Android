/* Actual raw path traversal and short-leg sampling from bots.c. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
typedef int boolean;
typedef float real;
typedef union real_point3d { struct { real x,y,z; }; real n[3]; } real_point3d;
#define TRUE 1
#define FALSE 0
#define NONE (-1)
#define MIN(a,b) ((a)<(b)?(a):(b))
struct path_step { long surface_index; real_point3d point; };
struct path_node { short depth,parent_node_index; long surface_index; real_point3d entry_point; };
struct path_state {
    boolean destination_valid;
    short node_count,closest_node_index;
    struct { long surface_index; real_point3d point; } destination;
    real_point3d closest_point;
    struct path_node node_list[80];
};
static struct path_state search;
static struct { struct path_state *search; } bots_globals={&search};
static int calls,blocked,checks;
#define CHECK(x) do { checks++; if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);return 1;} } while(0)
static short path_node_from_hash_table(struct path_state *s,long surface) {
    short i;for(i=0;i<s->node_count;i++) if(s->node_list[i].surface_index==surface) return i;return NONE;
}
static boolean bots_objective_search(real_point3d const *start,real_point3d const *goal,real_point3d *ground,boolean require_complete) {
    (void)start;(void)require_complete;*ground=*goal;calls++;return !blocked;
}
#include "vip_navigation.inc"
static void route(real_point3d const *points,short count) {
    short i;memset(&search,0,sizeof(search));search.destination_valid=TRUE;search.node_count=count;
    search.destination.surface_index=count-1;search.destination.point=points[count-1];
    for(i=0;i<count;i++) {
        search.node_list[i].depth=i;search.node_list[i].parent_node_index=i-1;
        search.node_list[i].surface_index=i;search.node_list[i].entry_point=points[i];
    }
}
static int near(real a,real b) { return fabsf(a-b)<0.001f; }
int main(void) {
    real_point3d corners[3]={{{0,0,0}},{{0,4,0}},{{6,4,0}}},out[8];
    real_point3d ramp[2]={{{0,0,0}},{{0,3,4}}},long_route[70];
    int i,before;
    route(corners,3);
    CHECK(bots_objective_route_steps(&corners[0],&corners[2],2,3,TRUE,out));
    CHECK(calls==1&&near(out[0].x,0)&&near(out[0].y,2));
    CHECK(near(out[1].x,0)&&near(out[1].y,4));
    CHECK(near(out[2].x,2)&&near(out[2].y,4)); /* follow corner, not diagonal through wall */
    CHECK(bots_objective_route_steps(&corners[0],&corners[2],8,2,TRUE,out));
    CHECK(near(out[0].x,4)&&near(out[1].x,6)); /* short end clamps to extraction */
    route(ramp,2);
    CHECK(bots_objective_route_steps(&ramp[0],&ramp[1],2.5f,3,TRUE,out));
    CHECK(near(out[0].y,1.5f)&&near(out[0].z,2));
    CHECK(near(out[1].y,3)&&near(out[1].z,4)&&near(out[2].z,4));
    blocked=1;CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],2,3,TRUE,out));blocked=0;
    before=calls;
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],2,0,TRUE,out));
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],2,9,TRUE,out));
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],0,1,TRUE,out));
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],NAN,1,TRUE,out));
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],INFINITY,1,TRUE,out));
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],2,1,TRUE,NULL));
    CHECK(calls==before);
    for(i=0;i<70;i++) {long_route[i].x=i;long_route[i].y=long_route[i].z=0;}
    route(long_route,70);
    CHECK(bots_objective_route_steps(&long_route[0],&long_route[69],2,3,TRUE,out));
    CHECK(near(out[2].x,6)); /* long routes may use their valid prefix */
    CHECK(!bots_objective_route_steps(&long_route[0],&long_route[69],16,8,TRUE,out));
    CHECK(bots_objective_route_steps(&long_route[0],&long_route[69],16,8,FALSE,out));
    CHECK(near(out[7].x,64)); /* clamp to the prefix, never jump to the far goal */
    route(corners,3);search.destination.surface_index=99;search.closest_node_index=1;
    search.closest_point=corners[1];
    CHECK(bots_objective_route_steps(&corners[0],&corners[2],2,3,FALSE,out));
    CHECK(near(out[0].x,0)&&near(out[0].y,2)&&near(out[2].y,4));
    route(ramp,2);search.destination_valid=FALSE;
    CHECK(!bots_objective_route_steps(&ramp[0],&ramp[1],2,3,TRUE,out));
    printf("PASS VIP actual route sampling: %d checks\n",checks);return 0;
}
