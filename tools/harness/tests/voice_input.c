#include "harness.h"
#include <wchar.h>
#include <stdint.h>
#define HALO_ANDROID 1
typedef unsigned short WORD;
#define VOICE_FRAME_SAMPLES 8
#define VOICE_MACHINES 2
#define VOICE_MAXIMUM_PACKET 32
#define VOICE_CONFIG_TIMEOUT_MS 10000
#define VOICE_HELLO_MS 10000
#define VOICE_OPEN_MIC_LEVEL .1f
#define VOICE_OPEN_MIC_HOLD_MS 50
#define PIN(x,a,b) ((x)<(a)?(a):((x)>(b)?(b):(x)))
#define MIN(x,y) ((x)<(y)?(x):(y))
#define csstrcmp strcmp
#define csmemcmp memcmp
static int menu_active,playing=1,cinematic,keyboard,controller,network=1,allowed=1;
static const char *chat="push_to_talk";
static int writes,capture,packets,frames,console,typing;
static int radio_active,radio_opens,radio_closes,mic_ready=1;
static unsigned long now=1000,voice_settings_heard_at=1000,voice_hello_at=1000,voice_open_mic_until,voice_talked_at;
static int voice_session,voice_settings_heard=1,voice_microphone_wanted,voice_talked;
static int voice_muted[VOICE_MACHINES];
static wchar_t voice_muted_names[VOICE_MACHINES][12];
static struct {int kbps;} voice_settings={24};
static int32_t touch_state[7];
static int64_t touch_pressed_ns[17];
static int touch_lock;
#define TOUCH_INPUTS 17
#define TOUCH_TAP_NS 60000000LL
static int64_t now_ns(void){return 1000000000LL;}
static void pthread_mutex_lock(int *p){(void)p;}
static void pthread_mutex_unlock(int *p){(void)p;}
#include "host_read.inc"
static int touch_game_playing(void){return playing;}
static int touch_game_cinematic_playing(void){return cinematic;}
static const char *config_string(const char *key){CHECK(!strcmp(key,"audio.voice_chat"),"unexpected setting");return chat;}
static int config_write(const char *key,const char *value){CHECK(!strcmp(key,"audio.voice_chat"),"unexpected write");chat=value;writes++;return 1;}
#include "touch_talk.inc"
struct platform_input_state {int unused;};
#define MAXIMUM_BINDINGS 2
#define HALO_KEYBOARD_PUSH_TO_TALK 0
static int bindings[1][2];
static void bindings_read(void){}
static void platform_input_read(struct platform_input_state *s,int reset){(void)s;(void)reset;}
static int input_held(struct platform_input_state *s,int binding){(void)s;(void)binding;return keyboard;}
static int controller_remap_talk(void){return controller;}
#include "held.inc"
static float config_real(const char *key){(void)key;return 1.f;}
static unsigned long system_milliseconds(void){return now;}
static short network_game_client_get_local_machine_index(void){return 0;}
static int voice_network_game(void){return network;}
static int voice_host(void){return 0;}
static void voice_host_update(void){}
static void voice_machine_name(int i,wchar_t *name){(void)i;name[0]=0;}
static int voice_may_talk(void){return allowed;}
static void voice_audio_set_volume(float v){(void)v;}
static int voice_audio_microphone(int open){capture=open;return open&&mic_ready;}
static void voice_audio_ptt(int active){if(active!=radio_active){if(active)radio_opens++;else radio_closes++;}radio_active=active;}
static void voice_end_session(void){capture=voice_microphone_wanted=0;}
static int voice_audio_read_frame(float *f){(void)f;return frames++==0;}
static float voice_audio_level(float *f){(void)f;return 1.f;}
static int voice_packet_limit(int kbps){(void)kbps;return VOICE_MAXIMUM_PACKET;}
static int voice_audio_encode(float *f,int kbps,byte *packet,int max){(void)f;(void)kbps;(void)packet;(void)max;return 4;}
static void voice_send(byte *packet,int length){(void)packet;if(length)packets++;}
static int console_is_active(void){return console;}
static int network_chat_typing(void){return typing;}
#include "update.inc"
static void tick(void){frames=0;now+=20;network_voice_update();}
int main(int argc,char **argv){
 const char *name;
 CHECK(argc==2,"case required");name=argv[1];
 if(!strcmp(name,"touch-release")){
  chat="off";touch_state[6]=1<<17;tick();
  CHECK(capture&&packets==1&&writes==1&&!strcmp(chat,"push_to_talk"),"touch must enable manual talk before mode read");
  CHECK(voice_session&&voice_talked&&voice_talked_at==now,"successful transmission did not publish speaking status");
  tick();CHECK(writes==1&&packets==2,"held input rewrote config or stopped talking");
  touch_state[6]=0;tick();CHECK(!capture&&packets==2,"release left capture or packets active");
 }else if(!strcmp(name,"open-to-manual")){
  chat="open_mic";tick();CHECK(capture&&packets==1,"existing open mic changed");
  touch_state[6]=1<<17;tick();CHECK(writes==1&&packets==2,"touch did not select manual talk");
  touch_state[6]=0;tick();CHECK(!capture&&packets==2,"manual off resumed old open mic");
 }else if(!strcmp(name,"menus")){
  touch_state[6]=1<<17;menu_active=1;tick();CHECK(!capture&&!packets,"menu sent touch voice");
  menu_active=0;cinematic=1;tick();CHECK(!capture&&!packets,"cinematic sent touch voice");
  cinematic=0;playing=0;tick();CHECK(!capture&&!packets,"outside gameplay sent touch voice");
 }else if(!strcmp(name,"keyboard-controller")){
  keyboard=1;tick();CHECK(capture&&packets==1,"keyboard PTT lost");
  keyboard=0;controller=1;tick();CHECK(capture&&packets==2,"controller PTT lost");
  controller=0;tick();CHECK(!capture&&packets==2,"released controller still captures");
  chat="off";keyboard=1;tick();CHECK(!capture&&packets==2&&!writes,"keyboard overrode voice Off");
 }else if(!strcmp(name,"host-policy")){
  touch_state[6]=1<<17;allowed=0;tick();CHECK(!capture&&!packets,"touch bypassed host voice policy");
  allowed=1;voice_settings_heard=0;tick();CHECK(!capture&&!packets,"missing host settings allowed capture");
 }else if(!strcmp(name,"chat-console")){
  touch_state[6]=1<<17;console=1;tick();CHECK(!capture&&!packets,"console did not suppress PTT");
  console=0;typing=1;tick();CHECK(!capture&&!packets,"text chat did not suppress PTT");
 }else if(!strcmp(name,"session")){
  touch_state[6]=1<<17;tick();CHECK(capture,"no initial voice");
  network=0;tick();CHECK(!capture,"leaving kept microphone open");
 }else if(!strcmp(name,"tap-stretch")){
  int32_t read[7];touch_state[6]=1<<17;host_touch_read(read);CHECK(read[6]&(1<<17),"voice bit lost");
  touch_state[6]=0;touch_pressed_ns[0]=now_ns()-1000;host_touch_read(read);
  CHECK((read[6]&1)&&!(read[6]&(1<<17)),"voice release inherited gamepad tap stretching");
 }else if(!strcmp(name,"radio-cues")){
  keyboard=1;tick();CHECK(radio_opens==1&&radio_active,"PTT did not key the radio");
  tick();CHECK(radio_opens==1,"held PTT repeated its start cue");
  keyboard=0;tick();CHECK(!capture&&radio_closes==1,"release did not close capture and radio");
  keyboard=1;mic_ready=0;tick();CHECK(radio_opens==1,"failed microphone keyed the radio");
  mic_ready=1;allowed=0;tick();CHECK(radio_opens==1,"host denial keyed the radio");
  allowed=1;tick();CHECK(radio_opens==2,"ready microphone did not start PTT");
  voice_settings_heard=0;tick();CHECK(!capture&&!radio_active&&radio_closes==2,"lost policy kept radio open");
 }else CHECK(0,"unknown case");
 return 0;
}
