/* Real touch predicate, tap-to-A path, guest vote and host majority code.
 * The engine/session/menu callbacks are a small fake world, not a LAN test. */
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
typedef int boolean;
#define TRUE 1
#define FALSE 0
#define NONE (-1)
#define HALO_PORT_MAXIMUM_NETWORK_MACHINES 4
#define NUMBEROF(a) ((long)(sizeof(a)/sizeof((a)[0])))
#define TICKS_PER_SECOND 30
#define _error_silent 0
#define TOUCH_PRESS_POLLS 2
#define XINPUT_GAMEPAD_A 0
static int role,game,playing,local_skip,now,saving,skips,chat,clicks,menu,menu_active;
static int skip_polls,chat_taps;
static float chat_tap_x,chat_tap_y;
static void *cinematic_globals;
static struct {boolean cinematic_started;} coop_presentation;
static struct {
 boolean voted,offered;short votes,voters;
 long client_heard_times[4],client_vote_times[4],cooldown_until;
 boolean requested,skip_save_written;
} skip_vote;
struct distributed_coop_skip_vote {unsigned char voted;};
struct touch_menu_output {int clicks,click_x,click_y;};
typedef struct {unsigned char bAnalogButtons[8];} XINPUT_GAMEPAD;
static int coop_host(void){return role==1;}
static int coop_client(void){return role==2;}
static int game_in_progress(void){return game;}
static int cinematic_in_progress(void){return playing;}
static int cinematic_can_be_skipped(void){return local_skip;}
static int main_saving_map(void){return saving;}
static long game_time_get(void){return now;}
static long local_player_get_next(long i){(void)i;return 0;}
static short distributed_client_machines(long *out,int count){assert(count>=2);out[0]=1;out[1]=2;return 2;}
static void main_skip_cinematic(void){skips++;}
static void error(int level,const char *format,...){(void)level;(void)format;}
static int network_chat_controller(void){return chat;}
static void menu_setup(void){}
static void touch_menu_read(int *m,struct touch_menu_output *out){(void)m;memset(out,0,sizeof(*out));out->clicks=clicks;out->click_x=25;out->click_y=50;clicks=0;}
static void platform_video_drawable_size(int *w,int *h){*w=*h=100;}
static void platform_log(const char *fmt,...){(void)fmt;}
#include "coop_touch_skip.inc"
static void reset(void){
 role=2;game=playing=1;local_skip=0;now=100;saving=skips=0;chat=-1;
 clicks=skip_polls=menu_active=chat_taps=0;cinematic_globals=(void*)1;
 memset(&skip_vote,0,sizeof(skip_vote));
 skip_vote.offered=skip_vote.skip_save_written=1;
 coop_presentation.cinematic_started=1;
 memset(skip_vote.client_heard_times,0xff,sizeof(skip_vote.client_heard_times));
 memset(skip_vote.client_vote_times,0xff,sizeof(skip_vote.client_vote_times));
}
static int tap(void){XINPUT_GAMEPAD pad={{0}};clicks=1;touch_input_gamepad(&pad);return pad.bAnalogButtons[0]!=0;}
static void heartbeat(int machine,int voted){
 struct distributed_coop_skip_vote vote={(unsigned char)voted};network_coop_handle_skip_vote(machine,&vote);
}
int main(int argc,char **argv){
 const char *test=argc>1?argv[1]:"";
 reset();
 if(!strcmp(test,"guest")){
  XINPUT_GAMEPAD pad={{0}};
  assert(!local_skip&&network_coop_skip_offered());
  assert(tap()); /* v108 fails here: a guest's local script flag stays false */
  assert(network_coop_vote_skip()&&skip_vote.voted&&skips==0);
  touch_input_gamepad(&pad);assert(pad.bAnalogButtons[0]);
  memset(&pad,0,sizeof(pad));touch_input_gamepad(&pad);assert(!pad.bAnalogButtons[0]);
 }else if(!strcmp(test,"guards")){
  skip_vote.offered=0;assert(!tap());reset();
  coop_presentation.cinematic_started=0;assert(!tap());reset();
  playing=0;assert(!tap());reset();game=0;assert(!tap());reset();
  cinematic_globals=NULL;assert(!tap());reset();
  role=0;assert(!tap());local_skip=1;assert(tap());
  assert(!network_coop_vote_skip()); /* solo keeps the normal main skip path */
 }else if(!strcmp(test,"chat")){
  chat=0;assert(!tap());assert(chat_taps==1&&chat_tap_x==.25f&&chat_tap_y==.5f);
  reset();menu_active=1;assert(!tap());
 }else if(!strcmp(test,"guest-majority")){
  boolean voted;
  assert(tap());assert(network_coop_vote_skip());voted=skip_vote.voted;
  reset();role=1;local_skip=1;
  heartbeat(1,voted);heartbeat(2,0);host_count_skip_votes();
  assert(skip_vote.votes==1&&skip_vote.voters==3&&skips==0);
  heartbeat(2,1);host_count_skip_votes();
  assert(skip_vote.votes==2&&skip_vote.voters==3&&skips==1);
  host_count_skip_votes();assert(skips==1); /* in-flight repeats cannot skip twice */
 }else if(!strcmp(test,"host-vote")){
  role=1;local_skip=1;heartbeat(1,0);heartbeat(2,0);
  assert(network_coop_vote_skip());host_count_skip_votes();
  assert(skip_vote.votes==1&&skip_vote.voters==3&&skips==0);
  heartbeat(1,1);host_count_skip_votes();assert(skips==1);
 }else if(!strcmp(test,"offer-lifecycle")){
  role=1;local_skip=0;host_count_skip_votes();assert(!skip_vote.offered);
  reset();role=1;local_skip=1;saving=1;skip_vote.skip_save_written=0;
  host_count_skip_votes();assert(!skip_vote.offered);
  saving=0;host_count_skip_votes();assert(skip_vote.offered);
  skip_vote.cooldown_until=now+60;host_count_skip_votes();assert(!skip_vote.offered);
 }else return 2;
 printf("PASS co-op touch skip: %s\n",test);return 0;
}
