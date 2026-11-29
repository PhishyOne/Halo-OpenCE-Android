/* The real Royale goal chooser, with a small deterministic world. */
#include "harness.h"
#include <math.h>
enum {_bots_goal_none,_bots_goal_item,_bots_goal_objective};
struct object_datum {struct {long parent_object_index;real_point3d position;} object;};
struct unit_datum {struct {float shield_vitality;} object;};
struct player_datum {long unit_index;};
struct bots_bot {
 long goal_kind,goal_tick,item_index,item_check_tick,next_royale_cover_tick;
 long target_player_index,target_seen_tick,hurt_tick,player_index;
 real_point3d goal_point,target_last_position;
};
struct bots_tick {struct unit_datum *unit;struct player_datum *player;
 real_point3d position;long now,weapon_index;boolean fighting;};
static struct {real_point3d roam_points[10];long roam_point_count;} bots_globals;
static int active=1,safe_to_loot=1,available=33,visible=0,route=1,scans,routes;
static float search_radius;
static struct object_datum item={{NONE,{4,0,0}}};
#define TICKS_PER_SECOND 30
static boolean battle_royale_island_active(void){return active;}
static boolean battle_royale_island_can_loot(const real_point3d *p){(void)p;return safe_to_loot;}
static struct object_datum *object_try_and_get(long i){return i==33?&item:NULL;}
static struct object_datum *object_get(long i){return object_try_and_get(i);}
static long bots_find_item(struct bots_bot *b,struct unit_datum *u,const real_point3d *p,float radius)
{(void)b;(void)u;(void)p;scans++;search_radius=radius;return available;}
static long bots_surface_below(const real_point3d *p,real_point3d *out){if(out)*out=*p;return 5;}
static void bots_set_goal(struct bots_bot *b,long kind,const real_point3d *p,long surface)
{(void)surface;b->goal_kind=kind;b->goal_point=*p;}
static float bots_distance2d(const real_point3d *a,const real_point3d *b)
{float x=a->x-b->x,y=a->y-b->y;return sqrtf(x*x+y*y);}
static boolean bots_line_of_sight(long unit,const real_point3d *a,const real_point3d *b,long target)
{(void)unit;(void)a;(void)b;(void)target;return visible;}
static boolean bots_objective_route(const real_point3d *a,const real_point3d *b,real_point3d *out)
{(void)a;routes++;*out=*b;return route;}
static void platform_log(const char *f,...){(void)f;}
#include "under_test.inc"
int main(int argc,char **argv)
{
 struct bots_bot bot={0};struct unit_datum unit={{.3f}};struct player_datum player={1};
 struct bots_tick tick={&unit,&player,{0,0,0},100,NONE,TRUE};int i;
 char const *case_name;
 if(argc!=2)return 2;
 case_name=argv[1];
 bot.target_player_index=2;bot.target_seen_tick=bot.hurt_tick=100;
 bots_globals.roam_point_count=10;
 for(i=0;i<10;i++)bots_globals.roam_points[i]=(real_point3d){4+i,0,0};
 CASE("unarmed") {CHECK(bots_royale_goal(&bot,&tick),"no weapon priority");CHECK(bot.goal_kind==_bots_goal_item&&bot.item_index==33&&search_radius==30,"wrong weapon goal");return 0;}
 CASE("already-looting") {bot.goal_kind=_bots_goal_item;bot.item_index=33;CHECK(bots_royale_goal(&bot,&tick)&&!scans,"abandoned valid weapon");return 0;}
 CASE("unsafe-rotation") {safe_to_loot=0;CHECK(!bots_royale_goal(&bot,&tick)&&!scans&&!routes,"looted instead of rotating");return 0;}
 tick.weapon_index=7;
 CASE("cover") {CHECK(bots_royale_goal(&bot,&tick)&&bot.goal_kind==_bots_goal_objective&&routes==1,"no reachable occluded goal");tick.now++;CHECK(bots_royale_goal(&bot,&tick)&&routes==1,"cover goal churn");return 0;}
 CASE("open-ground") {visible=1;CHECK(!bots_royale_goal(&bot,&tick)&&!routes,"open ground treated as cover");return 0;}
 CASE("inaccessible") {route=0;CHECK(!bots_royale_goal(&bot,&tick),"inaccessible cover selected");return 0;}
 CASE("healthy") {unit.object.shield_vitality=1;bot.hurt_tick=0;CHECK(!bots_royale_goal(&bot,&tick)&&!routes,"healthy bot constantly flees");return 0;}
 CASE("bounded") {route=0;CHECK(!bots_royale_goal(&bot,&tick)&&routes==2,"unbounded path searches");return 0;}
 return 2;
}
