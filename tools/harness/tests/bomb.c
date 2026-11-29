/* Compile the exact VIP engine against a small fake native world.
 * This exercises its real round state, roster, equipment and packet logic,
 * not a second implementation of the mode. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include <stdarg.h>
#include <stdlib.h>

typedef int boolean;
typedef unsigned char byte;
typedef unsigned short word;
typedef float real;
typedef union real_point3d { struct { real x,y,z; }; real xyz[3]; } real_point3d;
#define TRUE 1
#define FALSE 0
#define NONE (-1L)
#define MAX(a,b) ((a)>(b)?(a):(b))
#define VALID_INDEX(i,n) ((i)>=0&&(i)<(n))
#define NUMBEROF(a) ((long)(sizeof(a)/sizeof((a)[0])))
#define FLAG(i) (1u<<(i))
#define TEST_FLAG(f,i) ((f)&FLAG(i))
#define SET_FLAG(f,i,v) ((v)?((f)|=FLAG(i)):((f)&=~FLAG(i)))
#define DATUM_INDEX_TO_ABSOLUTE_INDEX(i) ((i)&65535L)
#define csmemset memset
#define csmemcpy memcpy
#define ustrncpy wcsncpy
#define HALO_PORT_MAXIMUM_NETWORK_PLAYERS 128
#define MAXIMUM_WEAPONS_PER_UNIT 4
#define NUMBER_OF_UNIT_GRENADE_TYPES 2
#define UNIT_CONTROL_GUNNER_MASK 0x7c00
#define game_engine_slayer 2
#define game_engine_ctf 1
#define _game_mode_bomb 5
#define _netgame_flag_ctf_flag 0
#define _object_mask_projectile 1
enum { _object_dead_bit, _object_shield_depleted_bit, _object_shield_charging_bit,
       _object_shield_over_charging_bit, _unit_control_use_equipment_bit, _game_variant_no_shields_bit,
       _unit_seat_driver_bit, _unit_seat_gunner_bit };
enum get_score_type { _get_score_individual, _get_score_team };
struct network_player { wchar_t name[32]; int machine_index,controller_index,player_list_index; };
struct player_datum {
    struct network_player network_player_data;
    long unit_index,team_index,respawn_timer,respawn_penalty;
    int quit_out_of_game;
};
struct unit_datum {
    int definition_index;
    struct { real_point3d position; long parent_object_index; float maximum_shield_vitality,shield_vitality; unsigned int damage_flags; } object;
    struct {
        long player_index,weapon_object_indices[MAXIMUM_WEAPONS_PER_UNIT],equipment_object_index;
        char grenade_counts[2];
        float primary_trigger;
        unsigned int control_flags;
    } unit;
};
struct data_iterator { int pos; long datum_index; };
struct tag_block { int count; void *address; };
struct scenario_netgame_flag { real_point3d position; };
struct scenario { struct tag_block netgame_flags; };
struct player_starting_location { short team_index, game_types[4]; };
struct unit_seat { unsigned int flags; };
struct unit_definition { struct { struct tag_block seats; } unit; };
struct object_iterator { int pos; long index; };
struct game_variant {
    struct { long lives; int odd_man_out; unsigned int flags; } universal_variant;
    struct { struct { int kill_in_order; } slayer; } game_engine_variant;
};
struct game_engine {
    boolean (*initialize_for_new_map)(void);
    void (*update)(void);
    void (*player_killed_player)(long,long,long,boolean);
    boolean (*allow_pick_up)(long,long);
    long (*get_player_score)(long,enum get_score_type);
    wchar_t *(*format_player_score)(long,wchar_t*);
    wchar_t *(*format_team_name)(long,wchar_t*);
    wchar_t *(*format_score_name)(wchar_t*);
    void *format_message;
    long (*did_player_win)(long);
};
static struct game_variant variant;
static struct game_engine slayer;
static struct player_datum players[4];
static struct unit_datum units[4];
static long player_ids[4],unit_ids[4];
static struct scenario_netgame_flag flags[2];
static struct scenario map;
static struct player_starting_location spawns[4];
static struct unit_definition vehicle_def;
static int client, mode, map_bad, game_over, tick, game_number, kills, deletes, base_inits;
static int marker[3];
static int checks;
#define CHECK(x) do { checks++; if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);exit(1);} } while(0)
static short game_modes_mode(void) { return mode; }
static int network_game_distributed_client(void) { return client; }
static void *network_game_get_game(void) { return &variant; }
static long network_game_get_number_of_games_played(void) { return game_number; }
static long game_time_get(void) { return tick; }
static boolean game_engine_in_play(void) { return !game_over; }
static void game_engine_end_game(void) { game_over++; }
static struct game_variant *game_engine_get_variant(void) { return &variant; }
static struct player_datum *player_try_and_get(long index) {
    int i; for(i=0;i<4;i++) if(index!=NONE&&player_ids[i]==index)return &players[i];return NULL;
}
static struct unit_datum *unit_try_and_get(long index) {
    int i;for(i=0;i<4;i++)if(index!=NONE&&unit_ids[i]==index)return &units[i];return NULL;
}
static void *player_data;
static void data_iterator_new(struct data_iterator *it,void *data) {(void)data;it->pos=0;}
static void *data_iterator_next(struct data_iterator *it) {
    while(it->pos<4) {int i=it->pos++;if(player_ids[i]!=NONE){it->datum_index=player_ids[i];return &players[i];}}
    return NULL;
}
static struct scenario *global_scenario_get(void) {return &map;}
static long find_netgame_flag(real_point3d *p,real r,real h,short type,short team) {
    (void)p;(void)r;(void)h;(void)type;
    return map_bad&&team==1?NONE:team;
}
#define TAG_BLOCK_GET_ELEMENT(b,i,t) (&((t *)(b)->address)[i])
static short player_get_starting_location_count(void) {return 4;}
static struct player_starting_location *player_get_starting_location(short i) {return &spawns[i];}
static boolean match_game_type(long mode_index,long n,const short *types) {(void)n;return mode_index==types[0];}
static struct unit_definition *unit_definition_get(long index) {(void)index;return &vehicle_def;}
static int bots_machine_is_bot(long m) {return m>=64;}
static void game_engine_clear_goal_position(short i) {assert(VALID_INDEX(i,3));marker[i]=0;}
static void game_engine_set_goal_position(short i,const real_point3d *p,real h,const char *name,
        long player,short team,long ignore) {
    (void)p;(void)h;(void)name;(void)player;(void)team;(void)ignore;assert(VALID_INDEX(i,3));marker[i]=1;
}
static void unit_delete_all_weapons(long index) {
    int i;struct unit_datum *u=unit_try_and_get(index);assert(u);
    for(i=0;i<MAXIMUM_WEAPONS_PER_UNIT;i++)u->unit.weapon_object_indices[i]=NONE;
}
static void unit_delete_current_equipment(long index) {unit_try_and_get(index)->unit.equipment_object_index=NONE;}
static void unit_kill_no_statistics(long index) {kills++;unit_try_and_get(index)->object.damage_flags|=FLAG(_object_dead_bit);}
static void object_iterator_new(struct object_iterator *it,unsigned int mask,byte fl) {(void)mask;(void)fl;it->pos=0;}
static void *object_iterator_next(struct object_iterator *it) {if(it->pos>=2)return NULL;it->index=it->pos++;return it;}
static void object_delete(long index) {(void)index;deletes++;}
static void platform_log(const char *fmt,...) {(void)fmt;}
static int usnprintf(wchar_t *buf,int n,const wchar_t *fmt,...) {(void)fmt;wcsncpy(buf,L"TEST",n);return 4;}
static int usprintf(wchar_t *buf,const wchar_t *fmt,...) {va_list ap;int n;va_start(ap,fmt);n=vswprintf(buf,32,fmt,ap);va_end(ap);return n;}
static boolean base_init(void) {base_inits++;return TRUE;}
static boolean normal_pickup(long u,long w) {(void)u;(void)w;return TRUE;}

struct player_action { unsigned long control_flags; struct { real i,j; } throttle; };
#define _unit_control_action_bit 16
#include "bomb_policy.h"
#include "bomb_impl.inc"
static void arm(int i) {
    units[i].object.damage_flags=0;units[i].object.parent_object_index=NONE;
    units[i].unit.player_index=player_ids[i];players[i].unit_index=unit_ids[i];
}
static void setup(int number) {
    int i;
    memset(players,0,sizeof(players));memset(units,0,sizeof(units));
    memset(&variant,0,sizeof(variant));memset(&slayer,0,sizeof(slayer));
    memset(flags,0,sizeof(flags));memset(spawns,0,sizeof(spawns));memset(marker,0,sizeof(marker));
    client=map_bad=game_over=tick=kills=deletes=base_inits=0;game_number=number;mode=_game_mode_bomb;
    flags[1].position.x=20.0f;map.netgame_flags.count=2;map.netgame_flags.address=flags;
    for(i=0;i<4;i++) {
        player_ids[i]=0x10000+i;unit_ids[i]=200+i;players[i].team_index=i%2;
        players[i].network_player_data.machine_index=i;players[i].network_player_data.player_list_index=i;
        swprintf(players[i].network_player_data.name,32,L"Spartan%d",i);
        units[i].object.position.x=(i%2)*20.0f;
        spawns[i].team_index=i%2;spawns[i].game_types[0]=game_engine_ctf;arm(i);
    }
    slayer.initialize_for_new_map=base_init;slayer.allow_pick_up=normal_pickup;
    CHECK(bomb_engine_get(&slayer)->initialize_for_new_map());
    CHECK(base_inits==1&&state.phase==BOMB_WAITING&&bomb_staging());
}
static void valid(void) {
    CHECK(bomb_state_valid(&state,game_number,0,128));
}
static void begin(void) {
    update();tick+=BOMB_STAGE_TICKS;update();
    CHECK(state.phase==BOMB_ACTIVE);CHECK(!bomb_staging());valid();
}
static void next_tick(long index,int held) {
    struct player_action action;
    tick++;memset(&action,0,sizeof(action));if(held)action.control_flags=FLAG(_unit_control_action_bit);
    if(index!=NONE)bomb_player_action(index,&action);
    update();valid();
}
static void plant(void) {
    long index=carrier();int i;
    CHECK(index!=NONE);
    units[DATUM_INDEX_TO_ABSOLUTE_INDEX(index)].object.position=anchors[1-state.attack_team];
    for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(index,1);
    CHECK(state.phase==BOMB_PLANTED&&state.carrier_slot==-1&&state.progress==0);
}
static void kill_side(int side) {
    int i;for(i=0;i<4;i++)if(players[i].team_index==side)units[i].object.damage_flags|=FLAG(_object_dead_bit);
}
static void test_rounds(void) {
    int side,i;
    for(side=0;side<2;side++) {
        setup(side);begin();
        CHECK(state.attack_team==side&&state.carrier_slot==side);
        CHECK(!bomb_out(player_ids[side]));
        CHECK(bomb_out(NONE));
        plant();kill_side(side);next_tick(NONE,0);
        CHECK(state.phase==BOMB_PLANTED&&state.score[0]==0&&state.score[1]==0);
        tick=state.phase_tick+BOMB_FUSE_TICKS;update();
        CHECK(state.phase==BOMB_INTERMISSION&&state.reason==BOMB_EXPLODED&&state.score[side]==1);valid();
        i=state.revision;update();CHECK(state.revision==i&&state.score[side]==1);
        tick+=BOMB_STAGE_TICKS;update();
        CHECK(state.phase==BOMB_WAITING&&state.attack_team==1-side&&!bomb_out(0));valid();
        for(i=0;i<4;i++){unit_ids[i]+=100;arm(i);}
        tick++;update();tick+=BOMB_STAGE_TICKS;update();CHECK(state.phase==BOMB_ACTIVE);
        CHECK(kills==2&&deletes==2);
        kill_side(1-side);next_tick(NONE,0);
        CHECK(state.reason==BOMB_ATTACKERS_DEAD&&state.score[side]==2);
        setup(side);begin();kill_side(1-side);next_tick(NONE,0);
        CHECK(state.reason==BOMB_DEFENDERS_DEAD&&state.score[side]==1);
        setup(side);begin();tick=state.phase_tick+BOMB_ROUND_TICKS;update();
        CHECK(state.reason==BOMB_TIMEOUT&&state.score[1-side]==1);valid();
        setup(side);begin();plant();kill_side(1-side);next_tick(NONE,0);
        CHECK(state.reason==BOMB_DEFENDERS_DEAD&&state.score[side]==1);
    }
}
static void test_interactions(void) {
    int i,revision;
    struct player_action action={0};
    setup(0);begin();units[0].object.position=anchors[1];
    for(i=0;i<30;i++)next_tick(player_ids[0],1);
    CHECK(state.progress==30);revision=state.revision;update();CHECK(state.progress==30&&state.revision==revision);
    next_tick(player_ids[0],0);CHECK(state.progress==0&&state.actor_slot==-1);
    for(i=0;i<20;i++)next_tick(player_ids[0],1);
    action.control_flags=FLAG(_unit_control_action_bit);action.throttle.i=1;
    tick++;CHECK(!bomb_player_action(player_ids[0],&action));update();CHECK(state.progress==0);
    units[0].object.position.x=0;next_tick(player_ids[0],1);CHECK(state.progress==0);
    plant();
    for(i=0;i<30;i++)next_tick(player_ids[1],1);
    CHECK(state.progress==30);
    next_tick(player_ids[1],0);CHECK(state.progress==0);
    for(i=0;i<BOMB_DEFUSE_TICKS-1;i++)next_tick(player_ids[1],1);
    CHECK(state.phase==BOMB_PLANTED&&state.progress==149);
    next_tick(player_ids[1],1);CHECK(state.reason==BOMB_DEFUSED&&state.score[1]==1);
    setup(0);begin();plant();
    tick=state.phase_tick+BOMB_FUSE_TICKS-BOMB_DEFUSE_TICKS;
    for(i=0;i<BOMB_DEFUSE_TICKS;i++)next_tick(player_ids[1],1);
    CHECK(state.reason==BOMB_EXPLODED&&state.score[0]==1);
    setup(0);begin();plant();
    for(i=0;i<30;i++)next_tick(player_ids[1],1);
    units[1].object.damage_flags=FLAG(_object_dead_bit);next_tick(player_ids[1],1);
    CHECK(state.progress==0&&state.actor_slot==-1&&state.phase==BOMB_PLANTED);
    /* A bot stops at the site and uses the same timed interaction. */
    setup(0);players[0].network_player_data.machine_index=64;players[2].network_player_data.machine_index=65;
    begin();CHECK(state.carrier_slot==0);units[0].object.position=anchors[1];
    for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(player_ids[0],0);
    CHECK(state.phase==BOMB_PLANTED);
}
static void test_drop_roster_and_abort(void) {
    real_point3d point;
    setup(0);begin();units[0].object.position.x=8;next_tick(NONE,0);
    units[0].object.damage_flags=FLAG(_object_dead_bit);next_tick(NONE,0);
    CHECK(state.phase==BOMB_ACTIVE&&state.carrier_slot==-1&&state.position[0]==8);
    CHECK(bomb_bot_goal(player_ids[2],&point)&&point.x==8);
    units[1].object.position.x=8;next_tick(NONE,0);CHECK(state.carrier_slot==-1);
    units[2].object.position.x=8;next_tick(NONE,0);CHECK(state.carrier_slot==2);
    players[2].network_player_data.name[0]='X';next_tick(NONE,0);
    CHECK(state.reason==BOMB_ATTACKERS_DEAD); /* recycled identity cannot stay alive */
    setup(0);begin();units[2].object.position.x=4;players[0].quit_out_of_game=1;next_tick(NONE,0);CHECK(state.carrier_slot==-1);
    units[2].object.position=units[0].object.position;next_tick(NONE,0);CHECK(state.carrier_slot==2);
    setup(0);begin();units[2].object.position.x=4;units[0].object.damage_flags=FLAG(_object_dead_bit);
    unit_ids[0]++;arm(0);CHECK(!participant(player_ids[0]));next_tick(NONE,0);CHECK(state.carrier_slot==-1);
    setup(0);map_bad=1;update();CHECK(game_over==1&&state.reason==BOMB_ABORTED);valid();
    setup(0);players[1].quit_out_of_game=players[3].quit_out_of_game=1;
    tick=BOMB_WAIT_TICKS;update();CHECK(game_over==1&&state.reason==BOMB_ABORTED);valid();
    setup(0);begin();client=1;kill_side(0);tick++;update();CHECK(state.phase==BOMB_ACTIVE&&game_over==0);
}
static void test_series(void) {
    int number,bits,round,winner_side,reason;
    struct distributed_bomb_state s;
    for(number=0;number<2;number++)for(bits=0;bits<128;bits++) {
        memset(&s,0,sizeof(s));s.game_number=number;s.actor_slot=s.carrier_slot=-1;
        for(round=0;round<7;round++) {
            s.round_index=round;s.attack_team=(number+round)&1;s.phase=BOMB_ACTIVE;s.reason=BOMB_NONE;
            winner_side=(bits>>round)&1;reason=winner_side==s.attack_team?BOMB_DEFENDERS_DEAD:BOMB_ATTACKERS_DEAD;
            CHECK(bomb_end_round(&s,100+round,reason));
            CHECK(bomb_state_valid(&s,number,0,128));
            CHECK(!bomb_end_round(&s,100+round,reason));
            if(s.phase==BOMB_FINISHED) {
                CHECK(s.score[winner_side]==4&&s.score[1-winner_side]<4);break;
            }
        }
        CHECK(s.phase==BOMB_FINISHED);
    }
    CHECK(bomb_outcome(1,0,1,1199,0)==BOMB_NONE);
    CHECK(bomb_outcome(1,0,1,1199,1)==BOMB_DEFUSED);
    CHECK(bomb_outcome(1,0,1,1200,1)==BOMB_EXPLODED);
}
static void test_wire(void) {
    byte buffer[sizeof(state)+1];struct distributed_bomb_state good,bad;
    int i;
    setup(0);begin();good=state;
    CHECK(bomb_write_network_state(buffer,sizeof(buffer))==64);
    CHECK(!bomb_write_network_state(buffer,63));
    CHECK(!bomb_read_network_state(buffer,64,TRUE));client=1;
    CHECK(bomb_read_network_state(buffer,64,TRUE));
    for(i=0;i<64;i++)CHECK(!bomb_read_network_state(buffer,i,TRUE));
    CHECK(!bomb_read_network_state(buffer,65,TRUE));
    bad=good;bad.revision--;memcpy(buffer,&bad,64);CHECK(!bomb_read_network_state(buffer,64,FALSE));
    bad=good;bad.position[0]+=1;memcpy(buffer,&bad,64);CHECK(!bomb_read_network_state(buffer,64,FALSE));
#define BAD(field,value) do {bad=good;bad.revision++;bad.field=(value);memcpy(buffer,&bad,64);CHECK(!bomb_read_network_state(buffer,64,FALSE));}while(0)
    BAD(game_number,4);BAD(phase,99);BAD(phase_tick,-1);BAD(round_index,7);
    BAD(attack_team,1);BAD(score[0],4);BAD(carrier_slot,128);BAD(carrier_identity,0);
    BAD(position[0],1e30f);BAD(position[1],(0.0f/0.0f));BAD(actor_slot,128);
    BAD(progress,1000);BAD(progress,1);BAD(reason,BOMB_DEFUSED);
#undef BAD
    CHECK(!memcmp(&state,&good,64));
    setup(0);begin();plant();good=state;client=1;
    memcpy(buffer,&good,64);CHECK(bomb_read_network_state(buffer,64,TRUE));
}
int main(void) {
    test_rounds();test_interactions();test_drop_roster_and_abort();test_series();test_wire();
    printf("PASS Bomb Run native engine: %d checks\n",checks);return 0;
}
