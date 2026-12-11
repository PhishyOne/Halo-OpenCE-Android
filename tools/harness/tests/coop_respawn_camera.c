#include "harness.h"
typedef void (*director_camera_update_proc)(void);
struct director {director_camera_update_proc camera_proc;byte camera_data[64];};
struct first_person_camera {int unused;};
struct dead_camera {long unit_index;};
struct player_datum {long unit_index;struct {int deaths;} statistics;};
static struct director director;
static struct player_datum player;
static int scripted,following,force_calls;
static boolean *director_camera_scripted=&scripted;
static short director_game_camera_modes[3];
static void first_person_camera_update(void){}
static void following_camera_update(void){}
static void dead_camera_update(void){}
static void scripted_camera_update(void){}
static void flying_camera_update(void){}
static struct director *director_get(short p){(void)p;return &director;}
static long local_player_get_player_index(short p){(void)p;return 0;}
static struct player_datum *player_get(long p){(void)p;return &player;}
static int players_coop_waiting_to_start(long p){(void)p;return FALSE;}
static int network_game_distributed_client(void){return TRUE;}
static void first_person_camera_new(struct first_person_camera *c){(void)c;}
static void director_set_camera(short p,director_camera_update_proc proc,boolean blend){(void)p;(void)blend;director.camera_proc=proc;}
static void director_rotate_cameras(short p,short const *m,short n){(void)p;(void)m;(void)n;}
/* The ordinary perspective check changes only when the seat changes.
   A forced transition must also handle a stale callback with the same seat. */
static void director_choose_game_perspective(short p,boolean force){(void)p;if(force){force_calls++;director.camera_proc=following?following_camera_update:first_person_camera_update;}}
static int coop_spectating(void){return TRUE;}
static long coop_spectate_unit(short p){(void)p;return 2;}
static void dead_camera_new(struct dead_camera *c,short p,long u){(void)p;c->unit_index=u;}
static void coop_spectate_camera(struct dead_camera *c){(void)c;}
#include "under_test.inc"
int main(int argc,char **argv)
{
 char const *case_name;
 if(argc!=2)return 2;
 case_name=argv[1];player.unit_index=1;player.statistics.deaths=1;
 director.camera_proc=scripted_camera_update;
 CASE("stale_script") {director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==first_person_camera_update&&force_calls==1,"live player still watching host callback");return 0;}
 CASE("vehicle") {following=1;director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==following_camera_update,"vehicle perspective lost");return 0;}
 CASE("cinematic") {scripted=1;director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==scripted_camera_update&&!force_calls,"active cutscene interrupted");return 0;}
 CASE("dead") {player.unit_index=NONE;director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==dead_camera_update&&!force_calls,"dead player left spectating");return 0;}
 CASE("respawn") {director.camera_proc=dead_camera_update;director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==first_person_camera_update,"dead camera survived respawn");return 0;}
 CASE("healthy") {director.camera_proc=first_person_camera_update;director_choose_camera_game(0,FALSE,FALSE);CHECK(!force_calls,"healthy first person reset");return 0;}
 CASE("debug") {director.camera_proc=flying_camera_update;director_choose_camera_game(0,FALSE,FALSE);CHECK(director.camera_proc==flying_camera_update&&!force_calls,"debug view stolen");return 0;}
 return 2;
}
