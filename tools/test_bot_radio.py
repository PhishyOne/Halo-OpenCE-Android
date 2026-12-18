"""Real name grammar, Opus bank validation, squad follow and temporary orders."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def probe(source, *args):
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"radio"
        subprocess.run([os.environ.get("CC","cc"),"-std=gnu11","-Werror","-I.", "-x","c","-",
                        "-ldl","-lm","-pthread","-o",str(exe)],cwd=ROOT,input=source,text=True,check=True)
        subprocess.run([str(exe),*args],cwd=ROOT,check=True,timeout=10)


class BotRadioTests(unittest.TestCase):
    def test_names(self):
        src=(ROOT/"port/linux/game/bots.c").read_text().split("void bots_network_player(")[1]
        names=re.findall(r'"([A-Za-z]+)"',src.split("};",1)[0])
        self.assertEqual(len(names),127)
        self.assertEqual(len(set(names)),127)
        self.assertTrue(all(len(n)<=11 for n in names))
        speech=(ROOT/"port/android/host/radio_words.h").read_text().split("radio_names[]")[1]
        vocab=re.findall(r'"([a-z |]+)"',speech.split("};",1)[0])
        self.assertEqual(len(vocab),127)
        aliases={"Bisenti":"be sent tea","Polaski":"pulaski","Rawley":"raleigh","Wellsley":"wellesley"}
        for name,allowed in zip(names,vocab):
            self.assertIn(aliases.get(name,name.lower()),allowed.split("|"))

    def test_calls_and_clips(self):
        probe(r'''
#define RADIO_PROBE
#include "port/android/host/host_radio.c"
#include <assert.h>
int main(void) {
    unsigned char all[127],copy[4096],bank[750000];
    int i,n;
    char phrase[120],grammar[12288];
    FILE *f=fopen("port/android/app/src/main/assets/bot_radio.opuspack","rb");
    assert(f);
    n=fread(bank,1,sizeof(bank),f);fclose(f);
    assert(!load_lines(bank,n-1));
    assert(load_lines(bank,n));
    atomic_store(&ready,1);atomic_store(&foreground,1);
    for(i=0;i<CLIPS;i++) assert(host_android_radio(3,i,copy,NULL)>0);
    assert(!host_android_radio(3,CLIPS,copy,NULL));
    assert(!host_android_radio(3,-1,copy,NULL));
    memset(all,1,sizeof(all));
    assert(radio_grammar(grammar,sizeof(grammar),all));
    assert(!radio_grammar(grammar,60,all));
    for(i=0;i<127;i++){
        char words[90],*p;
        strcpy(words,radio_names[i]);
        for(p=strtok(words,"|");p;p=strtok(NULL,"|")){
            assert(radio_parse(p,all)==(i+1)*RADIO_STRIDE);
            snprintf(phrase,sizeof(phrase),"%s follow me",p);
            assert(radio_parse(phrase,all)==(i+1)*RADIO_STRIDE+4);
            all[i]=0;assert(!radio_parse(phrase,all));all[i]=1;
        }
    }
    for(i=0;radio_phrases[i].phrase;i++){
        snprintf(phrase,sizeof(phrase),"jenkins %s",radio_phrases[i].phrase);
        int request=radio_phrases[i].intent;
        assert(radio_parse(phrase,all)==(request<=RADIO_MEMBER?2*RADIO_STRIDE+request:0));
        snprintf(phrase,sizeof(phrase),"squad %s",radio_phrases[i].phrase);
        assert(radio_parse(phrase,all)==(radio_group_command(request)?128*RADIO_STRIDE+request:0));
    }
    {
        const char *result="{\"conf\":1,\"text\":\"johnson drive\",\"end\":0.5}";
        short sound[16000]={0};
        assert(radio_complete(result,all,sound,16000)==RADIO_STRIDE+10);
        for(i=11000;i<14000;i++) sound[i]=1200;
        assert(radio_complete(result,all,sound,16000)==RADIO_UNCLEAR);
        assert(!radio_parse("squad do not drive",all));
        assert(!radio_parse("jenkins do not join my squad",all));
        assert(!radio_parse("go here",all));
    }
    assert(!radio_parse("jenkins do not get out",all));
    assert(!radio_parse("jenkins johnson",all));
    assert(!radio_parse("jenkins [unk]",all));
    assert(!radio_parse("i think johnson",all));
    assert(!radio_parse("follow me",all));
    assert(!radio_parse("jenkins do not follow me",all));
    assert(radio_parse("hey jenkins hold here",all)==2*RADIO_STRIDE+5);
    assert(radio_parse("jenkins as you were",all)==2*RADIO_STRIDE+6);
    assert(radio_result("{\"conf\":0.6,\"text\":\"jenkins follow me\"}",all)==RADIO_UNCLEAR);
    assert(radio_result("{\"conf\":1,\"text\":\"jenkins\"}",all)==2*RADIO_STRIDE);
    assert(host_android_radio(1,4,copy,all));
    assert(!host_android_radio(1,4,copy,all));
    host_android_radio(2,0,NULL,NULL);
    assert(!count && generation==1 && !outcome);
    return 0;
}
''')

    @staticmethod
    def bot_function(signature):
        source = (ROOT / "port/linux/game/bots.c").read_text()
        start = source.index(signature)
        return source[start:source.index('\n}', start) + 2]

    def order_fixture(self):
        return r'''
#include <assert.h>
#include <stddef.h>
#define NONE -1
#define TRUE 1
#define FALSE 0
#define BOTS_MAXIMUM 127
#define TICKS_PER_SECOND 30
#define _bots_goal_none 0
#define _bots_goal_objective 1
typedef int boolean;
typedef struct {float x,y,z;} real_point3d;
#include <string.h>
typedef float real;
typedef struct {float i,j,k;} real_vector3d;
struct path_step {real_point3d point;};
struct bots_bot {
    real_point3d goal_point,radio_point;
    int escape_until_tick,climb_start_tick,path_tick,path_short,item_index;
    real climb_best_distance,escape_direction;
    long goal_surface_index,goal_tick,path_failures,climb_until_tick;
    int squad_member;long squad_leader,squad_team;
    long quiet_until,low_until,target_seen_tick,target_player_index;
    int reload_requested;
    real radio_yaw,yaw,pitch;
    real_point3d target_last_position;
    long radio_vehicle,radio_seat,vehicle_press_tick,driver_vehicle_index,vehicle_ignore_index;
    long driver_progress_tick,driver_reverse_until_tick,vehicle_ignore_until_tick,next_vehicle_scan_tick;
    long vehicle_index,vehicle_seat_index,driver_seat_reserved;
    long radio_problem,radio_order,radio_life,radio_until,radio_caller,goal_kind,player_index,unit_index;
    struct {
        int valid,step_index,step_count,steps_finish_path;
        struct path_step steps[1];
    } path; };
struct player_datum {long team_index,unit_index,quit_out_of_game;wchar_t name[12];} players[3];
struct unit_datum {
    int definition_index;
    struct {long parent_object_index,damage_flags; real_point3d position; real_vector3d up,translational_velocity;} object;
    struct {int parent_seat_index,driver_object_index;} unit;
} objects[4];
struct unit_definition {struct {struct {int count;} seats;} unit;} hog={{{3}}};
struct object_iterator {int index;};
struct action {int control_flags;} input;
#define _bots_goal_vehicle 2
#define _unit_control_action_bit 0
#define UNIT_CONTROL_PORT_ACTION_ONLY_BIT 1
#define FLAG(b) (1<<(b))
#define TEST_FLAG(flags,bit) (flags)
#define object_try_and_get_and_verify_type(i,t) object_get(i)
#define unit_get(i) object_get(i)
#define unit_definition_get(i) (&hog)
#define tag_get_name(i) "warthog"
#define config_boolean(s) TRUE
#define object_iterator_new(it,m,f) ((it)->index=2)
#define object_iterator_next(it) (++(it)->index==3)
#define unit_seat_is_driver(i,s) ((s)==0)
#define unit_seat_is_gunner(i,s) ((s)==2)
static int moving_hog,claimed,driver_limit;
#define magnitude_squared3d(v) moving_hog
#define bots_vehicle_driver_claimed(b,t) claimed
#define bots_vehicle_driver_limit_reached(b) driver_limit
#define radio_reserved(b,t,s) reserved
#define bots_seat_available(u,t,s,e,g,r) (available&(1<<(s)))
#define unit_get_aiming_vector(u,a) (*(a)=(real_vector3d){1,0,0})
int reserved,available=7;
struct bots_tick {struct player_datum *player; struct unit_datum *object; long now; real_point3d position; struct unit_datum *unit; struct action *action;unsigned long flags; real move_direction,throttle_scale; int moving,fighting; long weapon_index;};
struct data_iterator {int datum_index;};
struct {struct bots_bot bots[127];} bots_globals;
int carrier,vip,evade,bomb;
#define player_get(i) (&players[i])
#define player_try_and_get(i) ((i)>=0 && (i)<3 ? &players[i] : NULL)
#define object_get(i) (&objects[i])
static long clock_tick=100;
#define game_time_get() clock_tick
#define bomb_enabled() bomb
#define vip_bot_evading(i) evade
#define bots_carries_objective(p,i) carrier
#define vip_player_is_vip(i) vip
#define data_iterator_new(it,data) ((it)->datum_index=-1)
#define data_iterator_next(it) (++(it)->datum_index<3?&players[(it)->datum_index]:NULL)
#include <math.h>
''' + self.bot_function('static real bots_distance3d(') + r'''
static long floor_surface=1;
#define bots_surface_below(a,b) ((*(b)=*(a)),floor_surface)
''' + self.bot_function('static void bots_set_goal(') + r'''
#include "port/linux/game/bot_radio_vehicle.h"
#include <math.h>
#define BOTS_PI 3.14159265f
#define BOTS_VEHICLE_SEEK_RADIUS 16.f
#define BOTS_VEHICLE_FLIP_APPROACH_RADIUS 1.4f
#define _bots_goal_vehicle_flip 3
#define _unit_control_weapon_primary_trigger_bit 2
#define _unit_control_weapon_secondary_trigger_bit 3
#define _unit_control_throw_grenade_bit 4
#define _unit_control_use_equipment_bit 5
#define _unit_control_crouch_modifier_bit 6
#define _unit_control_weapon_reload_bit 7
#define _collision_test_structure_bit 0
#define _collision_test_front_facing_surfaces_bit 1
static int can_flip,screened,reachable=1;
struct collision_result {real_point3d point;struct {real_vector3d n;} plane;};
#define collision_test_vector(f,p,v,u,h) (*(h)=(struct collision_result){{22,3,0},{{0,0,1}}},1)
#define unit_get_camera_position(i,p) (*(p)=objects[i].object.position)
#define bots_vehicle_can_flip(i) can_flip
#define bots_vehicle_flip_reserved(b,i) reserved

#define bots_vip_floor(a,b) ((*(b)=*(a)),1)
#define bots_objective_route(h,a,b) ((*(b)=*(a)),reachable)
#define bots_objective_cover(h,i,g) ((*(g)=(real_point3d){4,2,0}),1)
#define bots_vip_screened(a,b) screened
#define bots_current_weapon(u) 1
#define vip_enabled() vip
#include "port/linux/game/bot_radio_field.h"
#include "port/linux/game/bot_radio_orders.h"
'''

    def test_squad_dispatch(self):
        voice = (ROOT / 'port/linux/game/bot_radio.h').read_text()
        dispatch = voice[voice.index('static boolean radio_current('):voice.index('static void radio_update(')]
        test = (ROOT / 'tools/radio_squad_test.c').read_text()
        fixture = self.order_fixture().replace('players[3]', 'players[130]').replace('objects[4]', 'objects[130]')
        fixture = fixture.replace('(i)<3 ?', '(i)<130 ?').replace('datum_index<3?', 'datum_index<130?')
        fixture = fixture.replace('#define radio_reserved(b,t,s) reserved', '')
        fixture = fixture.replace('#include "port/linux/game/bot_radio_vehicle.h"',
                                  self.bot_function('static boolean radio_reserved(') +
                                  '\n#include "port/linux/game/bot_radio_vehicle.h"')
        probe(fixture + test.replace('/* DISPATCH */', dispatch))

    def test_marked_warthog_controls(self):
        # Feed a real mark through the driver's usual steering, progress
        # checks and throttle output. The ordinary objective is behind us.
        fixture = self.order_fixture()
        fixture = fixture.replace('goal_point,radio_point;', 'goal_point,radio_point,driver_progress_point;')
        fixture = fixture.replace('up,translational_velocity;', 'up,translational_velocity,forward;')
        fixture = fixture.replace('struct action {int control_flags;}',
            'struct action {int control_flags; float primary_trigger; '
            'struct {float yaw,pitch;} desired_facing; real_vector3d throttle;}')
        fixture = fixture.replace('#define tag_get_name(i) "warthog"', '#define tag_get_name(i) "vehicles/warthog"')
        probe(fixture+"""
#define HALO_ARM64_GUEST 1
#include "port/linux/game/bot_vehicle_driver_policy.h"
#define BOTS_DRIVER_PROGRESS_TICKS 90
#define BOTS_DRIVER_REVERSE_TICKS 30
#define BOTS_DRIVER_MIN_PROGRESS 1.f
#define _bots_goal_roam 4
#define platform_log(...)
static int defaults;
#define bots_objectives_active() 1
#define bots_choose_objective_goal(b,p) (++defaults, (b)->goal_kind=_bots_goal_objective,(b)->goal_point=(real_point3d){-6,0,0},1)
#define bots_pick_roam_goal(b,p) assert(0)
"""+self.bot_function('static real bots_distance2d(')+self.bot_function('static void bots_bot_driver_control(')+"""
int main(void) {
    struct bots_bot *bot=bots_globals.bots;
    struct bots_tick t={.now=clock_tick,.player=players,.object=objects,.unit=objects,.action=&input};
    struct unit_datum *v=&objects[3];
    bot->player_index=bot->unit_index=players[0].unit_index=0;
    players[1].unit_index=1;
    objects[0].object.parent_object_index=3;
    objects[1].object.parent_object_index=3;
    v->object.up.k=1;v->object.forward.i=1;v->unit.driver_object_index=0;
    assert(bots_radio_order(0,0,1,RADIO_MARK));
    assert(radio_movement(bot,&t)==2);
    bots_bot_driver_control(bot,0,&t,3,v);
    assert(defaults==0 && bot->goal_point.x==22 && bot->goal_point.y==3);
    assert(input.throttle.i>0 && input.desired_facing.yaw>.13 && input.desired_facing.yaw<.14);
    t.now+=95;
    assert(radio_movement(bot,&t)==2);
    bots_bot_driver_control(bot,0,&t,3,v);
    assert(input.throttle.i<0 && defaults==0);
    t.now+=31;
    assert(radio_movement(bot,&t)==2);
    bots_bot_driver_control(bot,0,&t,3,v);
    assert(input.throttle.i>0 && defaults==0);
    v->object.position.x=21;v->object.position.y=3;
    assert(radio_movement(bot,&t)==1 && bot->radio_order==RADIO_STOP);
    clock_tick=t.now;
    assert(bots_radio_order(0,0,1,RADIO_DRIVE));
    assert(!radio_movement(bot,&t));
    bots_bot_driver_control(bot,0,&t,3,v);
    assert(defaults==1 && bot->goal_point.x==-6);
    return 0;
}
""")

    def test_two_named_followers(self):
        probe(self.order_fixture() + r'''
#include "port/android/host/radio_words.h"
static void call(const char *line) {
    unsigned char roster[127]={1,1};
    int code=radio_parse(line,roster),slot=code/RADIO_STRIDE-1;
    assert(slot==0 || slot==1);
    assert(bots_radio_order(slot,slot,2,code%RADIO_STRIDE));
}
int main(void){
    struct bots_bot *johnson=bots_globals.bots,*jenkins=johnson+1;
    struct bots_tick a={players,objects,100,{0}},b={players+1,objects+1,100,{0}};
    int i;
    for(i=0;i<3;i++){
        players[i].unit_index=i;
        objects[i].object.parent_object_index=NONE;
        bots_globals.bots[i].player_index=bots_globals.bots[i].unit_index=i;
    }
    objects[2].object.position.x=10;
    call("jenkins follow me");
    assert(radio_movement(jenkins,&b)==2);
    clock_tick+=4*TICKS_PER_SECOND;
    call("johnson follow me");
    for(i=0;i<120*TICKS_PER_SECOND;i++,clock_tick++){
        a.now=b.now=clock_tick;
        objects[2].object.position.x+=.025f;
        assert(radio_movement(johnson,&a)==2);
        assert(radio_movement(jenkins,&b)==2);
        assert(fabs(jenkins->goal_point.x-objects[2].object.position.x)<1.5f);
        assert(fabs(johnson->goal_point.x-objects[2].object.position.x)<1.5f);
    }
    assert(!bots_radio_order(1,1,0,5));
    floor_surface=NONE;
    assert(radio_movement(jenkins,&b)==1);
    floor_surface=1;
    assert(radio_movement(jenkins,&b)==2);
    b.position.x=jenkins->goal_point.x-.8f;
    objects[2].object.position.x=jenkins->goal_point.x;
    assert(radio_movement(jenkins,&b)==1);
    objects[2].object.position.x+=1.2f;
    assert(radio_movement(jenkins,&b)==2);
    assert(jenkins->goal_point.x==objects[2].object.position.x);
    call("jenkins hold fire");
    call("johnson as you were");
    assert(!radio_movement(johnson,&a));
    assert(radio_movement(jenkins,&b)==2 && jenkins->quiet_until>b.now);
    call("johnson follow me");
    call("jenkins hold position");
    assert(radio_movement(jenkins,&b)==1 && radio_movement(johnson,&a)==2);
    b.now=clock_tick+8*TICKS_PER_SECOND;
    assert(!radio_movement(jenkins,&b) && !jenkins->radio_order);
    players[2].unit_index=3;
    assert(!radio_movement(johnson,&a) && !johnson->radio_order);
    assert(!radio_movement(jenkins,&b) && !jenkins->quiet_until);
    call("jenkins follow me");
    carrier=1;
    assert(!radio_movement(jenkins,&b) && !jenkins->radio_order);
    carrier=0;
    call("jenkins follow me");
    players[2].quit_out_of_game=1;
    assert(!radio_movement(jenkins,&b) && !jenkins->radio_order);
    return 0;
}
''')

    def test_followers_in_a_doorway(self):
        probe(self.order_fixture() + '''
#define HALO_ARM64_GUEST
#define object_datum unit_datum
''' + self.bot_function('static void bots_bot_yield(') + r'''
int main(void){
    struct bots_bot *johnson=bots_globals.bots,*jenkins=johnson+1;
    struct bots_tick tick={players+1,objects+1,100,{0}};
    int i;
    for(i=0;i<3;i++){
        players[i].unit_index=i;
        objects[i].object.parent_object_index=NONE;
        bots_globals.bots[i].player_index=bots_globals.bots[i].unit_index=i;
    }
    assert(bots_radio_order(1,1,2,4));
    assert(bots_radio_order(0,0,2,4));
    tick.moving=1; tick.throttle_scale=1;
    objects[0].object.position.x=.85f;
    objects[0].object.translational_velocity.i=.04f;
    bots_bot_yield(1,&tick);
    assert(tick.moving && tick.move_direction==0 && tick.throttle_scale==.75f);
    objects[0].object.position.x=.4f;
    bots_bot_yield(1,&tick);
    assert(!tick.moving);
    tick.moving=1; tick.throttle_scale=1;
    objects[0].object.position.x=2;
    bots_bot_yield(1,&tick);
    assert(tick.moving && tick.move_direction==0 && tick.throttle_scale==1);
    objects[0].object.position.x=.85f;
    objects[0].object.translational_velocity.i=-.04f;
    bots_bot_yield(1,&tick);
    assert(fabs(tick.move_direction)>3);
    objects[0].object.translational_velocity.i=.04f;
    tick.move_direction=0;
    johnson->radio_caller=1;
    bots_bot_yield(1,&tick);
    assert(fabs(tick.move_direction)>3);
    return 0;
}
''')

    def test_following_in_line(self):
        # Open lane with simple acceleration-free steps. Use the actual
        # straight-line fallback, walking and yield decisions. Reverse the
        # calls, vary their spacing, then miss the floor for half a second.
        movement = '\n'.join(self.bot_function('static ' + signature + '(')
                             for signature in ('real bots_angle_difference', 'real bots_distance2d',
                                               'boolean bots_follow_path', 'void bots_bot_walk',
                                               'void bots_bot_yield'))
        probe(self.order_fixture() + r'''
#define HALO_ARM64_GUEST
#define object_datum unit_datum
#define _bots_goal_roam 4
#define _bots_goal_enemy 5
#define _bots_goal_item 6
#define bots_weapon_loaded(i) 1.0f
#define BOTS_DEGREES (BOTS_PI/180.f)
#define BOTS_STEP_REACHED .5f
#define PIN(x,a,b) fminf(fmaxf(x,a),b)
#define _unit_control_jump_bit 8
#define bots_search(bot,index) ((bot)->path_tick=game_time_get())
#include "port/android/host/radio_words.h"
#include <stdio.h>
''' + movement + r'''
static void call(const char *line) {
    unsigned char roster[127]={1,1};
    int code=radio_parse(line,roster),slot=code/RADIO_STRIDE-1;
    assert(slot==0 || slot==1);
    assert(bots_radio_order(slot,slot,2,code%RADIO_STRIDE));
}
static void scenario(int reverse,int delay,int gap) {
    int i,j;
    float maxlag=0;
    memset(&bots_globals,0,sizeof(bots_globals));
    memset(objects,0,sizeof(objects));
    for(i=0;i<3;i++){
        players[i].unit_index=i;
        objects[i].object.parent_object_index=NONE;
        bots_globals.bots[i].player_index=bots_globals.bots[i].unit_index=i;
    }
    objects[0].object.position.x=.9f;
    objects[2].object.position.x=4.f;
    for(i=0;i<3600;i++){
        clock_tick=100+i;
        if(i==0)call(reverse?"johnson follow me":"jenkins follow me");
        if(i==delay)call(reverse?"jenkins follow me":"johnson follow me");
        floor_surface=(gap && i>=250 && i<265)?NONE:1;
        if(i%600<470)objects[2].object.position.x+=.06f;
        for(j=0;j<2;j++){
            struct bots_bot *b=bots_globals.bots+j;
            struct bots_tick tick={.player=&players[j],.object=&objects[j],.now=clock_tick,
                .position=objects[j].object.position,.throttle_scale=1.f,.weapon_index=NONE};
            float lag=objects[2].object.position.x-tick.position.x;
            int move=radio_movement(b,&tick);
            if(move==2){bots_bot_walk(b,&tick);bots_bot_yield(j,&tick);}
            if(i>=delay || j==1-reverse)assert(move);
            float vx=tick.moving?.09f*tick.throttle_scale*cosf(tick.move_direction):0;
            assert(vx>=0);
            objects[j].object.translational_velocity.i=vx;
            objects[j].object.position.x+=vx;
            if(lag>maxlag && i>delay+1200)maxlag=lag;
        }
    }
    assert(maxlag<3.f);
}
int main(void){
  int r,d,g;
  for(r=0;r<2;r++)for(d=120;d<=420;d+=150)for(g=0;g<2;g++)scenario(r,d,g);
}
''')

    def test_temporary_orders(self):
        probe(self.order_fixture() + r'''
int main(void){
    struct bots_bot *bot=&bots_globals.bots[0];
    struct bots_tick tick={players,objects,100,{0}};
    bot->player_index=0;bot->unit_index=0;
    players[1].unit_index=1;players[2].unit_index=2;
    objects[0].object.parent_object_index=NONE;
    objects[1].object.position.x=9;
    assert(bots_radio_order(0,0,1,4));
    assert(radio_movement(bot,&tick)==2);
    assert(!bots_radio_order(0,0,2,5));
    objects[1].object.position.x=1;
    assert(radio_movement(bot,&tick)==1);
    assert(bots_radio_order(0,0,1,6));
    assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,5));
    tick.now=340;
    assert(!radio_movement(bot,&tick));
    tick.now=105;carrier=1;
    assert(!bots_radio_order(0,0,1,4));
    assert(!bots_radio_order(0,0,1,5));
    vip=1;assert(bots_radio_order(0,0,1,5));
    evade=1;assert(!radio_movement(bot,&tick));
    assert(!bots_radio_order(0,0,1,5));
    evade=carrier=vip=0;
    assert(bots_radio_order(0,0,1,4));
    players[1].unit_index=3;
    assert(!radio_movement(bot,&tick));
    players[1].team_index=1;
    assert(!bots_radio_order(0,0,1,4));
    players[1].team_index=0;players[1].unit_index=1;
    objects[1].object.parent_object_index=3;
    objects[3].object.up.k=1;
    objects[3].unit.driver_object_index=NONE;
    tick.unit=objects; tick.action=&input;
    reserved=1;assert(!bots_radio_order(0,0,1,RADIO_GUN));reserved=0;
    available=3;assert(!bots_radio_order(0,0,1,RADIO_GUN));available=7;
    assert(bots_radio_order(0,0,1,RADIO_BOARD));
    assert(radio_movement(bot,&tick)==2 && bot->vehicle_seat_index==2);
    available=3;
    assert(!radio_movement(bot,&tick) && !bot->radio_order);
    assert(bots_radio_order(0,0,1,RADIO_PASSENGER));
    assert(radio_movement(bot,&tick)==2 && bot->vehicle_seat_index==1);
    objects[0].object.parent_object_index=3;
    objects[0].unit.parent_seat_index=1;
    assert(!radio_movement(bot,&tick));
    available=7;
    assert(bots_radio_order(0,0,1,RADIO_GUN));
    assert(radio_movement(bot,&tick)==1 && input.control_flags==3);
    objects[0].object.parent_object_index=NONE;
    assert(radio_movement(bot,&tick)==2 && bot->vehicle_seat_index==2);
    objects[0].object.parent_object_index=3;
    objects[0].unit.parent_seat_index=2;
    assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,RADIO_EXIT));
    tick.now+=31;input.control_flags=0;
    assert(radio_movement(bot,&tick)==1 && input.control_flags==3);
    objects[0].object.parent_object_index=NONE;
    assert(!radio_movement(bot,&tick) && bot->vehicle_ignore_until_tick>tick.now);
    assert(!bots_radio_order(0,0,1,RADIO_EXIT));
    objects[1].object.parent_object_index=NONE;
    assert(bots_radio_order(0,0,1,RADIO_DRIVE));
    assert(radio_movement(bot,&tick)==2 && bot->vehicle_seat_index==0);
    objects[0].object.parent_object_index=3;
    objects[0].unit.parent_seat_index=0;
    objects[3].unit.driver_object_index=0;
    assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,RADIO_STOP));
    assert(radio_movement(bot,&tick)==1);
    assert(bots_radio_order(0,0,1,RADIO_ROLL));
    assert(!radio_movement(bot,&tick));
    objects[0].object.parent_object_index=NONE;
    assert(bots_radio_order(0,0,1,RADIO_RALLY));
    objects[1].object.position.x=12;
    assert(bot->radio_point.x==1);
    assert(bots_radio_order(0,0,1,RADIO_ADVANCE));
    assert(bot->radio_point.x==18);
    assert(bots_radio_order(0,0,1,RADIO_LEFT));
    assert(bot->radio_point.x==15 && bot->radio_point.y==5);
    assert(bots_radio_order(0,0,1,RADIO_RIGHT) && bot->radio_point.y==-5);
    assert(bots_radio_order(0,0,1,RADIO_BACK) && bot->radio_point.x==8);
    assert(bots_radio_order(0,0,1,RADIO_MARK) && bot->radio_point.x==22);
    reachable=0;
    assert(!bots_radio_order(0,0,1,RADIO_LEFT) && bot->radio_order==RADIO_MARK);
    reachable=1;
    bot->target_seen_tick=90;bot->target_player_index=2;
    assert(!bots_radio_order(0,0,1,RADIO_COVER));
    screened=1;
    assert(bots_radio_order(0,0,1,RADIO_COVER));
    assert(bots_radio_order(0,0,1,RADIO_LOW));
    assert(bots_radio_order(0,0,1,RADIO_SILENT));
    assert(bot->radio_order==RADIO_COVER);
    tick.flags=60;radio_controls(bot,&tick);assert(tick.flags==64);
    assert(bots_radio_order(0,0,1,RADIO_UP));
    assert(bots_radio_order(0,0,1,RADIO_FIRE));
    tick.flags=60;radio_controls(bot,&tick);assert(tick.flags==60);
    assert(bots_radio_order(0,0,1,RADIO_RELOAD));
    radio_controls(bot,&tick);assert(tick.flags==128 && !bot->reload_requested);
    objects[1].object.parent_object_index=3;
    assert(!bots_radio_order(0,0,1,RADIO_FLIP));
    can_flip=1;
    assert(bots_radio_order(0,0,1,RADIO_FLIP));
    assert(radio_movement(bot,&tick)==2 && bot->goal_kind==_bots_goal_vehicle_flip);
    can_flip=0;assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,RADIO_WATCH_BACK));
    assert(radio_movement(bot,&tick)==1);
    radio_controls(bot,&tick);assert(bot->yaw==BOTS_PI);
    assert(!bots_radio_order(0,0,1,RADIO_VIP));
    vip=1;
    assert(bots_radio_order(0,0,1,RADIO_VIP));
    assert(radio_movement(bot,&tick)==2);
    vip=0;assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,RADIO_SILENT));
    players[1].unit_index=NONE;
    assert(!radio_movement(bot,&tick) && !bot->quiet_until);
    return 0;
}
''')

    def test_open_mic_speech_gate(self):
        # Exercise the same filter and frame size as Android. Speech comes
        # from the first spoken name in the shipped bank, no user recording.
        lib = ROOT / "port/third_party/rnnoise"
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/"mic"
            subprocess.run([os.environ.get("CC", "cc"), "-O2", "-std=gnu11",
                            "-I", str(lib/"include"), "port/android/host/host_speech.c",
                            *sorted((lib/"src").glob("*.c")), "-x", "c", "-",
                            "-lm", "-ldl", "-o", exe], cwd=ROOT, check=True, text=True, input=r'''
#include <assert.h>
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdint.h>
extern int host_android_speech(float *);
static unsigned seed=4137;
static float noise(void) {
    seed=1664525*seed+1013904223;
    return (seed>>8)/8388608.f-1;
}
int main(void) {
    float x[960];
    for(int i=0;i<5;i++) {
        for(int n=0;n<500;n++) {
            for(int j=0;j<960;j++) {
                int k=n*960+j;
                switch(i) {
                case 0: x[j]=0; break;
                case 1: x[j]=.06f*noise(); break;
                case 2: x[j]=.03f*sinf(k*.0078539816f)+.01f*sinf(k*.015707963f)+.012f*noise(); break;
                case 3: x[j]=k%8000==0?.65f:0; break;
                default: x[j]=.06f*sinf(k*.057595865f); break;
                }
            }
            assert(!host_android_speech(x));
        }
        host_android_speech(NULL);
    }
    void *lib=dlopen("libopus.so.0",RTLD_NOW);
    if(!lib) return 77;
    void *(*create)(int,int,int *)=dlsym(lib,"opus_decoder_create");
    int (*decode)(void *,const unsigned char *,int,float *,int,int)=dlsym(lib,"opus_decode_float");
    void (*destroy)(void *)=dlsym(lib,"opus_decoder_destroy");
    assert(create && decode && destroy);
    void *decoder=create(48000,1,NULL);
    FILE *f=fopen("port/android/app/src/main/assets/bot_radio.opuspack","rb");
    assert(f && decoder && !fseek(f,4,SEEK_SET));
    int n,sent=0;
    while((n=fgetc(f))>0) {
        unsigned char packet[255];
        assert(fread(packet,1,n,f)==(size_t)n);
        assert(decode(decoder,packet,n,x,960,0)==960);
        sent+=host_android_speech(x);
    }
    assert(n==0 && sent>=5);
    for(int i=0;i<50;i++) {
        float silence[960]={0};
        int active=host_android_speech(silence);
        if(i>=35) assert(!active);
    }
    host_android_speech(NULL);
    destroy(decoder);
    fclose(f);
    dlclose(lib);
    return 0;
}
''')
            run = subprocess.run([exe], cwd=ROOT, timeout=15)
            if run.returncode == 77:
                self.skipTest("noise checks passed, install libopus.so.0 to check speech")
            run.check_returncode()
