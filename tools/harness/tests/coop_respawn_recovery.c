/* Compile production recovery paths against a deterministic client world. */
#include "harness.h"
#define NO_PLAYER 255
#define MAXIMUM_TRACKED_OBJECTS 1
typedef unsigned short word;
#define _object_dead_bit 0
#define _distributed_object_dead_bit 0
#define _object_mask_unit 1
#define _object_mask_item 2
#define _distributed_object_carried_bit 1
#define _object_connected_to_map_bit 0
#define MAXIMUM_WEAPONS_PER_UNIT 4
#define PRESENTATION_SILENCE_TICKS 60
#define _distributed_message_coop_skip_vote 1
#define _distributed_to_host 1
struct object_datum {
 long definition_index;
 struct {int type,damage_flags,flags;long parent_object_index;} object;
 struct {byte grenade_counts[2];} unit;
};
struct distributed_object_change {
 long object_index,definition_index; byte owner_player_index;short owner_team_index,variant_number;
 int flags;real_point3d position;real_vector3d forward,up,translational_velocity,angular_velocity;
 real change_colors[4];
};
struct object_placement_data {
 long owner_player_index;short owner_team_index,variant_number;
 real_point3d position;real_vector3d forward,up,translational_velocity,angular_velocity;
 real change_colors[4];
};
struct player_datum {long unit_index;short local_player_index;};
static struct player_datum player;
static long controls[4];
static struct object_datum object;
static struct datum_header header;
static struct {long maximum_count,size;void *data;} header_array={1,sizeof(header),&header};
static typeof(header_array) *object_header_data=&header_array;
static long objects_client_has[1],objects_client_creating_index;
static int objects_client_creating,objects_client_deleting;
static struct {int creates,create_failures;} objects_statistics;
static int cooperative=1,deletes,creates,applies,failures,allocation_fails,detachments,attachments,control_resets,obsolete,kills;
static long handle=0x12340000;
static int network_coop_active(void){return cooperative;}
static long distributed_player_from_byte(byte p){return p==NO_PLAYER?NONE:p;}
static int distributed_player_is_local(long p){return p==0;}
static int distributed_client_change_valid(void const *c,void *f,void *u){(void)c;(void)f;(void)u;return TRUE;}
static struct object_datum *object_try_and_get(long h){return h==handle&&header.identifier?&object:NULL;}
static struct object_datum *object_get(long h){CHECK(h==handle,"wrong handle");return &object;}
#define unit_get object_get
#define csmemcpy memcpy
#define csmemset memset
static void distributed_object_move(long h,void const *p,void const *f,void const *u,void const *v,void const *a){(void)h;(void)p;(void)f;(void)u;(void)v;(void)a;}
static int distributed_client_own_object(long h){(void)h;return TRUE;}
static void distributed_client_apply_change(long h,struct distributed_object_change const *c){(void)h;(void)c;applies++;}
/* Existing delete/create primitives model reference cleanup and allocation failure. */
static void distributed_client_delete(long h){(void)h;deletes++;header.identifier=0;player.unit_index=controls[0]=NONE;}
static void object_delete_immediately(long h){(void)h;CHECK(objects_client_deleting,"delete outside authoritative cleanup");header.identifier=0;}
static void distributed_client_create_failed(void){failures++;}
static void object_placement_data_new(struct object_placement_data *p,long d,long o){(void)d;(void)o;memset(p,0,sizeof(*p));}
static long object_new(struct object_placement_data const *p){(void)p;CHECK(objects_client_creating&&objects_client_creating_index==handle,"create outside authoritative slot");creates++;if(allocation_fails)return NONE;header.identifier=0x1234;object.object.damage_flags=0;return handle;}
static struct player_datum *player_get(long p){CHECK(p==0,"wrong player");return &player;}
static long distributed_living_unit(struct player_datum const *p){return p->unit_index==NONE||object.object.damage_flags?NONE:p->unit_index;}
static long player_control_get_unit_index(short p){return controls[p];}
static void player_control_new_unit(short p,long u){controls[p]=u;control_resets++;}
static void network_player_detach_unit(long p){(void)p;player.unit_index=NONE;detachments++;}
static void network_player_attach_unit(long p,long u){(void)p;player.unit_index=u;controls[0]=u;attachments++;}
static void unit_kill(long u){(void)u;kills++;}
static void observer_obsolete_position(short p){(void)p;obsolete++;}
static struct {int host_camera,cinematic_started;long heard_time;} coop_presentation;
static int scripted,camera_calls,camera_proc,client=1,nothing=0,now=1;
static boolean *director_camera_scripted=&scripted;
static struct {int voted;} skip_vote;
struct distributed_coop_skip_vote_message {struct {byte voted;} vote;};
static int coop_client(void){return client;}
static void client_play_presentation(void){} /* deliberately no new packet */
static void players_vitality_keep(void){}
static int game_time_get(void){return now;}
static void client_cinematic_end(void){coop_presentation.cinematic_started=0;}
static void player_input_enable(int v){(void)v;}
static int network_coop_skip_offered(void){return FALSE;}
static void distributed_send(void *m,int t,int n,unsigned short s,int d){(void)m;(void)t;(void)n;(void)s;(void)d;}
static int coop_spectate_nothing_to_watch(short p){(void)p;return nothing;}
static void director_script_camera(int s){scripted=s;camera_proc=s?2:1;camera_calls++;}
#include "under_test.inc"
int main(int argc,char **argv)
{
 struct distributed_object_change change={0};char const *case_name;
 if(argc!=2)return 2;case_name=argv[1];
 header.identifier=0x1234;object.definition_index=1;object.object.type=0;
 object.object.parent_object_index=NONE;object.object.damage_flags=FLAG(_object_dead_bit);
 player.unit_index=controls[0]=NONE;player.local_player_index=0;
 change.object_index=handle;change.definition_index=1;change.owner_player_index=0;
 CASE("dead_replica") {
  distributed_client_create(&change);
  CHECK(deletes==1&&creates==1&&!object.object.damage_flags,"live snapshot reused the corpse");
  distributed_client_attach_unit(0,handle);
  CHECK(player.unit_index==handle&&controls[0]==handle&&attachments==1&&!kills&&!detachments,"repaired unit did not become playable");
  distributed_client_create(&change);distributed_client_attach_unit(0,handle);
  CHECK(deletes==1&&creates==1&&attachments==1,"healthy update rebuilt or reset the player");return 0;
 }
 CASE("host_dead") {change.flags=1;distributed_client_create(&change);CHECK(!deletes&&!creates&&applies==1,"host corpse revived");return 0;}
 CASE("remote") {change.owner_player_index=1;distributed_client_create(&change);CHECK(!deletes&&!creates,"remote unit replaced");return 0;}
 CASE("unowned") {change.owner_player_index=NO_PLAYER;distributed_client_create(&change);CHECK(!deletes&&!creates,"unowned AI replaced");return 0;}
 CASE("multiplayer") {cooperative=0;distributed_client_create(&change);CHECK(!deletes&&!creates,"multiplayer behavior changed");return 0;}
 CASE("healthy") {object.object.damage_flags=0;distributed_client_create(&change);CHECK(!deletes&&!creates,"healthy unit replaced");return 0;}
 CASE("nonunit") {object.object.type=1;distributed_client_create(&change);CHECK(!deletes&&!creates,"non-unit replaced");return 0;}
 CASE("allocation_failure") {allocation_fails=1;distributed_client_create(&change);CHECK(deletes==1&&failures==1&&player.unit_index==NONE,"failed create was attached");return 0;}
 CASE("controls") {object.object.damage_flags=0;player.unit_index=handle;distributed_client_attach_unit(0,handle);CHECK(controls[0]==handle&&control_resets==1&&obsolete==1&&!attachments&&!kills,"same-handle controls remained stale");distributed_client_attach_unit(0,handle);CHECK(control_resets==1,"controls reset on healthy tick");return 0;}
 CASE("remote_controls") {player.local_player_index=NONE;player.unit_index=handle;distributed_client_attach_unit(0,handle);CHECK(!control_resets,"remote controls touched");return 0;}
 CASE("cached_camera") {scripted=1;coop_presentation.host_camera=0;camera_proc=2;client_host_camera_set(FALSE);CHECK(!scripted&&camera_proc==1&&camera_calls==1,"cached camera state blocked recovery");client_host_camera_set(FALSE);CHECK(camera_calls==1,"healthy camera reset");return 0;}
 CASE("between_packets") {scripted=coop_presentation.host_camera=1;camera_proc=2;network_coop_client_tick();CHECK(!scripted&&camera_proc==1,"respawn waited for another presentation");return 0;}
 CASE("cinematic") {scripted=coop_presentation.host_camera=coop_presentation.cinematic_started=1;camera_proc=2;network_coop_client_tick();CHECK(scripted&&camera_proc==2&&!camera_calls,"cinematic camera stolen");return 0;}
 CASE("joining") {nothing=1;scripted=coop_presentation.host_camera=1;camera_proc=2;network_coop_client_tick();CHECK(scripted&&!camera_calls,"empty world lost joining camera");return 0;}
 CASE("silence") {now=61;scripted=coop_presentation.host_camera=coop_presentation.cinematic_started=1;network_coop_client_tick();CHECK(!scripted&&!coop_presentation.cinematic_started,"silence fallback broken");return 0;}
 CASE("not_client") {client=0;scripted=coop_presentation.host_camera=1;network_coop_client_tick();CHECK(scripted&&!camera_calls,"host camera touched");return 0;}
 return 2;
}
