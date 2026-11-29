#include "harness.h"
#define MAXIMUM_LOCAL_PLAYERS 4
#define MAXIMUM_GAMEPADS 4
#define FIRST_GAMEPAD_ANALOG_BUTTON 0
enum {_gamepad_analog_button_a,_object_dead_bit=0};
struct player_datum {
 short identifier;boolean quit_out_of_game;long unit_index;short team_index;
 struct {short controller_index;} network_player_data;
};
struct object_datum {struct {long damage_flags;} object;};
struct data_iterator {long datum_index;int next;};
struct gamepad_state {byte buttons[1];};
static struct data_array *player_data;
static struct object_datum objects[6];
static struct gamepad_state pad;
static long handles[6],coop_spectate_watched[4]={NONE,NONE,NONE,NONE};
static int multiplayer=1,teams=0,cooperative=0,keyboard=0,logs;
static struct player_datum *player_try_and_get(long h)
{
 int slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(h);struct player_datum *p;
 if(h==NONE||slot>=6)return NULL;
 p=datum_get(player_data,h);
 return (unsigned short)p->identifier==(unsigned short)((unsigned long)h>>16)?p:NULL;
}
static struct player_datum *player_get(long h)
{struct player_datum *p=player_try_and_get(h);CHECK(p,"invalid player handle");return p;}
static struct object_datum *object_try_and_get(long h){return h>=0&&h<6?&objects[h]:NULL;}
static boolean game_engine_running(void){return multiplayer;}
static boolean game_engine_has_teams(void){return teams;}
static boolean network_coop_active(void){return cooperative;}
static long local_player_get_player_index(short local){return local==0?handles[0]:NONE;}
static void data_iterator_new(struct data_iterator *i,struct data_array *a){(void)a;i->next=0;}
static void *data_iterator_next(struct data_iterator *i)
{
 while(i->next<6){int slot=i->next++;struct player_datum *p=(void *)(player_data->data+slot*player_data->size);
  if(p->identifier){i->datum_index=((long)(unsigned short)p->identifier<<16)|slot;return p;}}
 return NULL;
}
static struct gamepad_state const *input_get_gamepad_state(short c){return c==0?&pad:NULL;}
static byte input_abstraction_port_accept(short c){(void)c;return (byte)keyboard;}
static void platform_log(char const *f,...){(void)f;logs++;}
#include "under_test.inc"
int main(int argc,char **argv)
{
 char const *case_name;int i;long watched;
 if(argc!=2)return 2;case_name=argv[1];
 player_data=game_state_data_new("players",6,sizeof(struct player_datum));
 for(i=0;i<6;i++){struct player_datum *p;handles[i]=datum_new(player_data);p=player_get(handles[i]);p->unit_index=i;p->team_index=0;p->quit_out_of_game=i>=3;}
 player_get(handles[0])->unit_index=NONE;player_get(handles[1])->team_index=1;
 CASE("ffa") {CHECK(coop_spectating()&&coop_spectate_unit(0)==1,"FFA survivor missing");return 0;}
 CASE("team") {teams=1;CHECK(coop_spectate_unit(0)==2,"enemy disclosed to dead teammate");return 0;}
 CASE("dead") {objects[1].object.damage_flags=FLAG(_object_dead_bit);CHECK(coop_spectate_unit(0)==2,"dying unit selected");return 0;}
 CASE("quit") {player_get(handles[1])->quit_out_of_game=TRUE;CHECK(coop_spectate_unit(0)==2,"disconnected player selected");return 0;}
 CASE("cycle") {
  CHECK(coop_spectate_unit(0)==1,"initial target");pad.buttons[0]=1;
  CHECK(coop_spectate_unit(0)==2&&coop_spectate_unit(0)==2,"held jump cycled repeatedly");
  pad.buttons[0]=0;CHECK(coop_spectate_unit(0)==2,"release changed target");keyboard=1;
  CHECK(coop_spectate_unit(0)==1&&logs==3,"cycle did not wrap once");return 0;
 }
 CASE("retarget") {CHECK(coop_spectate_unit(0)==1,"initial target");objects[1].object.damage_flags=1;CHECK(coop_spectate_unit(0)==2,"did not retarget after death");return 0;}
 CASE("respawn") {CHECK(coop_spectate_unit(0)==1,"initial target");player_get(handles[0])->unit_index=0;CHECK(coop_spectate_unit(0)==NONE&&coop_spectate_player(0)==NONE,"respawn remained spectating");return 0;}
 CASE("stale") {
  CHECK(coop_spectate_unit(0)==1,"initial target");watched=handles[1];datum_delete(player_data,watched);handles[1]=datum_new(player_data);
  player_get(handles[1])->unit_index=3;CHECK(handles[1]!=watched&&coop_spectate_unit(0)==3&&coop_spectate_player(0)==handles[1],"stale handle reused");return 0;
 }
 CASE("empty") {player_get(handles[1])->unit_index=player_get(handles[2])->unit_index=NONE;CHECK(coop_spectate_unit(0)==NONE&&coop_spectate_player(0)==NONE,"invented spectator target");return 0;}
 CASE("bounds") {CHECK(coop_spectate_unit(-1)==NONE&&coop_spectate_unit(4)==NONE&&coop_spectate_player(-1)==NONE,"invalid local slot");return 0;}
 CASE("coop") {multiplayer=0;cooperative=1;teams=1;CHECK(coop_spectating()&&coop_spectate_unit(0)==1,"campaign spectating regressed");return 0;}
 return 2;
}
