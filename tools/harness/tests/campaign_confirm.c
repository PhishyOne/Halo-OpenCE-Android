#include "harness.h"
#include <wchar.h>
#define _game_connection_local 0
#define _game_connection_network_server 1
#define _game_connection_network_client 2
#define _network_game_server_state_ingame 3
#define _network_game_server_state_pregame 1
struct widget_instance {int unused;};
struct event_record {int unused;};
struct network_game_server {int state;};
static struct network_game_server server={3};
static struct {int reset_map,revert_map;} main_globals;
static struct {int closed,errors,reverts,syncs,disable,reloads,countdowns,local_dispose,local_init,local_players,bsp,input,clock_start,pulse;} calls;
static int coop=1,connection=1,saved=1,roster=1,has_server=1,reload_fails,paused,clock_tick=100;
static wchar_t const *last_error;
static int network_coop_active(void){return coop;}
static int game_connection(void){return connection;}
static int coop_host(void){return coop&&connection==1;}
static int main_coop_host(void){return coop_host();}
static int game_state_port_saved_game_valid(void){return saved;}
static int checkpoint_players_match(void){return roster;}
static void main_revert_map(void){main_globals.revert_map=1;}
static void main_reset_map(void){main_globals.reset_map=1;}
static void ui_widgets_close_all(void){calls.closed++;}
static void display_error_text_deferred(wchar_t const *message,int player){CHECK(player==NONE,"notice target");last_error=message;calls.errors++;}
static int game_time_get(void){return clock_tick;}
static void game_state_revert(void){calls.reverts++;clock_tick=20;}
static void network_coop_reverted(int before){CHECK(before==100,"old clock lost before restore");clock_tick=before;calls.syncs++;}
static void ui_widgets_disable_pause_game(int frames){CHECK(frames==30,"pause delay changed");calls.disable++;}
static int game_time_get_paused(void){return paused;}
static void scenario_switch_structure_bsp(int index){CHECK(!index,"initial BSP");calls.bsp++;}
static void game_dispose_from_old_map(void){calls.local_dispose++;}
static void input_flush(void){calls.input++;}
static void game_initialize_for_new_map(void){calls.local_init++;}
static void create_local_players(void){calls.local_players++;}
static void game_time_start(void){calls.clock_start++;}
static void game_initial_pulse(void){calls.pulse++;}
static struct network_game_server *global_network_game_server_get(void){return has_server?&server:NULL;}
static void network_game_server_port_cooperative_won(char const *next){CHECK(!next,"restart changed level");calls.reloads++;if(!reload_fails)server.state=1;}
static void network_game_server_port_countdown_begin(struct network_game_server *s,long duration){CHECK(s==&server&&s->state==1&&!duration,"countdown before shared reload or not immediate");calls.countdowns++;}
#include "under_test.inc"
int main(int argc,char **argv)
{
 struct widget_instance widget={0};struct event_record event={0};int deleted=0;char const *case_name;
 if(argc!=2)return 2;
 case_name=argv[1];
 CASE("host_checkpoint") {
  CHECK(pause_game_restart_at_checkpoint(&widget,&event,&deleted),"A rejected checkpoint");
  CHECK(main_globals.revert_map&&deleted&&calls.closed==1&&!calls.reverts,"confirmation did not queue safely");
  main_revert_map_private();
  CHECK(calls.reverts==1&&calls.syncs==1&&clock_tick==100&&!main_globals.revert_map&&calls.disable==1,"shared checkpoint or clock recovery failed");return 0;
 }
 CASE("missing_checkpoint") {saved=0;CHECK(pause_game_restart_at_checkpoint(&widget,&event,&deleted),"notice was not consumed");CHECK(calls.errors==1&&!main_globals.revert_map&&!deleted&&wcsstr(last_error,L"no saved checkpoint"),"missing checkpoint silently accepted");return 0;}
 CASE("changed_roster") {roster=0;pause_game_restart_at_checkpoint(&widget,&event,&deleted);CHECK(calls.errors==1&&!main_globals.revert_map,"checkpoint from another roster restored");return 0;}
 CASE("guest_checkpoint") {connection=2;pause_game_restart_at_checkpoint(&widget,&event,&deleted);CHECK(calls.errors==1&&!main_globals.revert_map&&wcsstr(last_error,L"Only the host"),"guest rewind accepted");return 0;}
 CASE("guest_restart") {connection=2;pause_game_restart_level(&widget,&event,&deleted);CHECK(calls.errors==1&&!main_globals.reset_map&&wcsstr(last_error,L"Only the host"),"guest restart accepted");return 0;}
 CASE("host_restart") {
  saved=0;CHECK(pause_game_restart_level(&widget,&event,&deleted),"A rejected restart");
  CHECK(main_globals.reset_map&&deleted&&calls.closed==1&&!calls.reloads,"restart ran during widget dispatch");
  main_reset_map_private();
  CHECK(calls.reloads==1&&calls.countdowns==1&&!calls.local_dispose&&!calls.local_players&&!main_globals.reset_map,"co-op restart reset only the local simulation");return 0;
 }
 CASE("restart_failure") {reload_fails=1;main_globals.reset_map=1;main_reset_map_private();CHECK(calls.errors==1&&calls.reloads==1&&!calls.countdowns&&!main_globals.reset_map&&!calls.local_init,"failed shared restart fell through to solo reset");return 0;}
 CASE("guest_private_reset") {connection=2;main_globals.reset_map=1;main_reset_map_private();CHECK(!calls.reloads&&!calls.local_init&&!main_globals.reset_map,"guest private reset mutated world");return 0;}
 CASE("guest_private_revert") {connection=2;main_globals.revert_map=1;main_revert_map_private();CHECK(!calls.reverts&&!main_globals.revert_map,"guest private revert mutated world");return 0;}
 CASE("checkpoint_invalidated") {main_globals.revert_map=1;saved=0;main_revert_map_private();CHECK(!calls.reverts&&!main_globals.revert_map,"queued revert ignored invalidation");return 0;}
 CASE("solo_checkpoint") {coop=0;connection=0;CHECK(pause_game_restart_at_checkpoint(&widget,&event,&deleted),"solo confirmation rejected");main_revert_map_private();CHECK(calls.reverts==1&&!calls.syncs&&!main_globals.revert_map,"solo checkpoint behavior changed");return 0;}
 CASE("solo_restart") {coop=0;connection=0;pause_game_restart_level(&widget,&event,&deleted);main_reset_map_private();CHECK(calls.local_dispose==1&&calls.local_init==1&&calls.local_players==1&&calls.bsp==1&&calls.input==1&&calls.clock_start==1&&calls.pulse==1&&calls.disable==1&&!main_globals.reset_map&&!calls.reloads,"solo restart behavior changed");return 0;}
 CASE("solo_paused") {coop=0;paused=1;main_globals.reset_map=1;main_reset_map_private();CHECK(main_globals.reset_map&&!calls.local_init,"paused solo restart lost its queue");return 0;}
 CASE("restart_not_playing") {server.state=1;CHECK(!network_game_server_port_cooperative_restart()&&!calls.reloads,"lobby restarted as a campaign");return 0;}
 CASE("restart_no_server") {has_server=0;CHECK(!network_game_server_port_cooperative_restart()&&!calls.reloads,"absent host restarted");return 0;}
 CASE("restart_not_coop") {coop=0;CHECK(!network_game_server_port_cooperative_restart()&&!calls.reloads,"multiplayer restarted as campaign");return 0;}
 return 2;
}
