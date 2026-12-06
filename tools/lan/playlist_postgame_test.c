/* Reuse the native adapter fixture, then drive the real scoreboard function. */
#define main launcher_fixture_main
#include "launcher_lan_test.c"
#undef main
typedef float real;
enum {game_engine_mode_active,game_engine_mode_postgame_delay,
    game_engine_mode_postgame_rasterize_delay,game_engine_mode_postgame_rasterize};
enum {_gamepad_analog_button_a,_gamepad_analog_button_b,game_engine_none=0};
static void *game_engine=(void*)1;
static struct {int postgame_state;float postgame_timer,postgame_progress;} game_engine_globals;
static struct {int game_engine_index;} global_variant;
static void career_video_state(int active,int tick){(void)active;(void)tick;}
static int game_time_get(void){return 0;}
static void career_record_update(int engine,const char *path){(void)engine;(void)path;}
static const char *game_loaded_level_path(void){return "levels\\test\\bloodgulch\\bloodgulch";}
static void rumble_clear_all_now(void){}
static int test_any_gamepad_button(int key){return key==0;}
static int touch_postgame_pressed(int key){(void)key;return 0;}
static void network_game_server_reset_to_pregame(struct network_game_server *s){(void)s;resets++;}
static void network_game_abort(void){}
#define HALO_ANDROID 1
#include "playlist_engine.inc"
int main(int argc,char **argv){
    int classic=argc>1&&!strcmp(argv[1],"classic");
    server.active=argc>1&&!strcmp(argv[1],"host");
    launcher_lan.active=launcher_lan.played=!classic;
    launcher_lan.completed=1;
    setenv("HALO_LOBBY_ROUND","0123456789abc",1);
    setenv("HALO_LOBBY_PLAYLIST",classic?"0":"1",1);
    game_engine_globals.postgame_state=game_engine_mode_postgame_rasterize;
    if(classic)server.active=1;
    game_engine_update_non_deterministic(1.f/30.f);
    if(classic)assert(resets==1&&!quit);
    else assert(resets==0&&quit==1); /* v109 restarts the old map or ignores guest Continue */
    puts("PASS actual scoreboard Continue routing");
    return 0;
}
