/* Compile the exact Bomb Run engine against a small fake native world.
 * This exercises its real round state, roster, equipment and packet logic,
 * not a second implementation of the mode. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include <stdarg.h>
#include <stdlib.h>
#include <math.h>

typedef int boolean;
typedef unsigned char byte;
typedef unsigned short word;
typedef float real;
typedef union real_point3d { struct { real x,y,z; }; real n[3]; } real_point3d;
#define REAL_MAX 3.402823466e38F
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
#define _object_mask_weapon 2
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
        short current_weapon_index,desired_weapon_index;
    } unit;
};
struct data_iterator { int pos; long datum_index; };
struct tag_block { int count; void *address; };
struct scenario_netgame_flag { real_point3d position; };
struct scenario_netgame_equipment { real_point3d position; };
struct scenario { struct tag_block netgame_flags,netgame_equipment; };
struct player_starting_location { short team_index, game_types[4]; real_point3d position; };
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
enum { TEST_PLAYERS=12 };
static struct player_datum players[TEST_PLAYERS];
static struct unit_datum units[TEST_PLAYERS];
static long player_ids[TEST_PLAYERS],unit_ids[TEST_PLAYERS];
static struct scenario_netgame_flag flags[2];
static struct scenario map;
static struct player_starting_location spawns[4];
static struct unit_definition vehicle_def;
static int client, mode, map_bad, game_over, tick, game_number, kills, deletes, base_inits;
static int marker[3];
struct object_datum {long definition_index;};
struct object_placement_data {real_point3d position;short owner_team_index;};
static struct object_datum skull;
struct object_header_datum {unsigned long flags;};
static struct object_header_datum skull_header;
#define _object_header_being_deleted_bit 3
static long skull_index;
static struct object_header_datum *object_header_get(long i) {
    assert(i!=NONE&&i==skull_index);return &skull_header;
}
static int skull_missing,skull_creation_failed;
static long get_ball_definition_index(void){return skull_missing?NONE:77;}
static struct object_datum *object_try_and_get_and_verify_type(long i,long mask) {
    (void)mask;return i!=NONE&&i==skull_index?&skull:NULL;
}
static void object_placement_data_new(struct object_placement_data *p,long d,long owner) {
    (void)d;(void)owner;memset(p,0,sizeof(*p));
}
static long object_new(struct object_placement_data *p) {
    (void)p;if(skull_creation_failed)return NONE;
    skull.definition_index=77;skull_index=9000;return skull_index;
}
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
    int i; for(i=0;i<TEST_PLAYERS;i++) if(index!=NONE&&player_ids[i]==index)return &players[i];return NULL;
}
static struct unit_datum *unit_try_and_get(long index) {
    int i;for(i=0;i<TEST_PLAYERS;i++)if(index!=NONE&&unit_ids[i]==index)return &units[i];return NULL;
}
static void *player_data;
static void data_iterator_new(struct data_iterator *it,void *data) {(void)data;it->pos=0;}
static void *data_iterator_next(struct data_iterator *it) {
    while(it->pos<TEST_PLAYERS) {int i=it->pos++;if(player_ids[i]!=NONE){it->datum_index=player_ids[i];return &players[i];}}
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
boolean bomb_can_delete_skull(long index);
static void object_delete(long index) {if(index==skull_index){assert(bomb_can_delete_skull(index));skull_index=NONE;return;}deletes++;}
static void unit_network_add_weapon(long u,long w,short slot) {unit_try_and_get(u)->unit.weapon_object_indices[slot]=w;}
static void unit_network_forget_weapon(long index,short slot) {
    struct unit_datum *u=unit_try_and_get(index);u->unit.weapon_object_indices[slot]=NONE;
    if(u->unit.current_weapon_index==slot)u->unit.current_weapon_index=0;
    if(u->unit.desired_weapon_index==slot)u->unit.desired_weapon_index=0;
}
static void player_control_set_desired_weapon(long index,short slot) {unit_try_and_get(index)->unit.desired_weapon_index=slot;}
static void platform_log(const char *fmt,...) {(void)fmt;}
static int usnprintf(wchar_t *buf,int n,const wchar_t *fmt,...) {(void)fmt;wcsncpy(buf,L"TEST",n);return 4;}
static int usprintf(wchar_t *buf,const wchar_t *fmt,...) {va_list ap;int n;va_start(ap,fmt);n=vswprintf(buf,32,fmt,ap);va_end(ap);return n;}
static boolean base_init(void) {base_inits++;return TRUE;}
static boolean normal_pickup(long u,long w) {(void)u;(void)w;return TRUE;}

struct player_action { unsigned long control_flags; struct { real i,j; } throttle; short desired_weapon_index;real primary_trigger; };
#define _unit_control_action_bit 16
#define _unit_control_swap_weapons_bit 17
#include "bomb_policy.h"
static int routes_bad;
static int next_random=NONE,random_calls;
static short local_random_range(short lo,short hi) {
    short choice=next_random==NONE?lo:(short)next_random;
    random_calls++;next_random=NONE;assert(choice>=lo&&choice<hi);return choice;
}
static boolean bots_objective_route(real_point3d const *start,real_point3d const *goal,real_point3d *ground) {
    (void)start;*ground=*goal;return !routes_bad;
}
static real_point3d cover_center;
static boolean bots_objective_cover(real_point3d const *center,long ordinal,real_point3d *point) {
    cover_center=*center;*point=*center;point->y+=ordinal%2?-4:4;return TRUE;
}
static int patrol_calls,patrol_missing;
static boolean bots_objective_patrol(real_point3d const *a,real_point3d const *b,
    real_point3d const *enemy,real_point3d const *from,real_point3d const *previous,long seed,real_point3d *point) {
    (void)b;(void)enemy;(void)from;(void)seed;patrol_calls++;
    *point=*a;point->x=previous?previous->x+2:a->x+5;point->y=20;return !patrol_missing;
}
#define HALO_ANDROID 1
static int audio[7];
static int host_android_announce_bomb(int event) {CHECK(event>=0&&event<7);audio[event]++;return 1;}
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
    memset(audio,0,sizeof(audio));
    memset(player_ids,0xff,sizeof(player_ids));memset(unit_ids,0xff,sizeof(unit_ids));
    patrol_calls=patrol_missing=0;routes_bad=0;skull_index=NONE;skull_missing=skull_creation_failed=0;
    next_random=NONE;random_calls=0;skull_header.flags=0;
    client=map_bad=game_over=tick=kills=deletes=base_inits=0;game_number=number;mode=_game_mode_bomb;
    map.netgame_equipment.count=0;
    flags[1].position.x=20.0f;map.netgame_flags.count=2;map.netgame_flags.address=flags;
    for(i=0;i<4;i++) {
        player_ids[i]=0x10000+i;unit_ids[i]=200+i;players[i].team_index=i%2;
        players[i].network_player_data.machine_index=i;players[i].network_player_data.player_list_index=i;
        swprintf(players[i].network_player_data.name,32,L"Spartan%d",i);
        units[i].object.position.x=(i%2)*20.0f;
        memset(units[i].unit.weapon_object_indices,0xff,sizeof(units[i].unit.weapon_object_indices));
        units[i].unit.weapon_object_indices[0]=1000+i;units[i].unit.weapon_object_indices[1]=2000+i;
        spawns[i].team_index=i%2;spawns[i].game_types[0]=game_engine_ctf;
        spawns[i].position.x=(i%2)*20.0f;spawns[i].position.y=8.0f;arm(i);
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
    if(index!=NONE) {
        struct unit_datum *u=unit_try_and_get(players[DATUM_INDEX_TO_ABSOLUTE_INDEX(index)].unit_index);
        action.desired_weapon_index=u->unit.current_weapon_index;
        bomb_player_action(index,&action);
        u->unit.current_weapon_index=action.desired_weapon_index;
    }
    update();valid();
}
static void plant(void) {
    long index=carrier();int i;
    CHECK(index!=NONE);
    units[DATUM_INDEX_TO_ABSOLUTE_INDEX(index)].object.position=anchors[1-state.attack_team];
    units[DATUM_INDEX_TO_ABSOLUTE_INDEX(index)].unit.current_weapon_index=2;
    for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(index,1);
    CHECK(state.phase==BOMB_PLANTED&&state.carrier_slot==-1&&state.progress==0);
}
static void test_unchanged_weapon_request(void) {
    int side,site,bot,i;
    struct player_action action;
    for(side=0;side<2;side++)for(site=0;site<2;site++)for(bot=0;bot<2;bot++) {
        long index;
        struct unit_datum *u;
        setup(side);
        if(bot)players[side].network_player_data.machine_index=64;
        begin();index=carrier();u=participant(index);
        u->object.position=site_point(site);u->unit.current_weapon_index=2;
        for(i=0;i<BOMB_PLANT_TICKS;i++) {
            tick++;memset(&action,0,sizeof(action));
            /* Production bot controls use NONE for no weapon request.
             * unit_control preserves the desired slot in this case. */
            action.desired_weapon_index=NONE;
            if(!bot)action.control_flags=FLAG(_unit_control_action_bit);
            bomb_player_action(index,&action);update();valid();
            if(i<BOMB_PLANT_TICKS-1)CHECK(state.progress==i+1);
        }
        CHECK(state.phase==BOMB_PLANTED && state.planted_site==site && audio[0]==1);
    }
}
static void test_deferred_skull_deletion(void) {
    long owned;
    setup(0);begin();owned=bomb_object;
    CHECK(bomb_can_delete_skull(owned));
    skull_header.flags=FLAG(_object_header_being_deleted_bit);
    bomb_object=NONE; /* remove_bomb clears its handle before the later callback */
    CHECK(bomb_can_delete_skull(owned));
    skull_header.flags=0;
    CHECK(!bomb_can_delete_skull(owned)); /* an unowned live skull remains protected */
    skull_header.flags=FLAG(_object_header_being_deleted_bit);mode=0;
    CHECK(!bomb_can_delete_skull(owned)); /* no change to ordinary Oddball */
    mode=_game_mode_bomb;skull_header.flags=0;bomb_object=owned;
    CHECK(!bomb_can_delete_skull(NONE));
    remove_bomb();CHECK(skull_index==NONE);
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
    setup(0);begin();units[0].object.position=anchors[1];units[0].unit.current_weapon_index=2;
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
    next_tick(player_ids[0],0);CHECK(units[0].unit.current_weapon_index==2&&state.progress==0);
    for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(player_ids[0],0);
    CHECK(state.phase==BOMB_PLANTED);
}
static void test_drop_roster_and_abort(void) {
    real_point3d point;
    setup(0);players[2].network_player_data.machine_index=64;begin();units[0].object.position.x=8;next_tick(NONE,0);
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
        memset(&s,0,sizeof(s));s.planted_site=-1;s.game_number=number;s.actor_slot=s.carrier_slot=-1;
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
    unsigned int i;
    setup(0);begin();good=state;
    CHECK(bomb_write_network_state(buffer,sizeof(buffer))==sizeof(state));
    CHECK(!bomb_write_network_state(buffer,sizeof(state)-1));
    CHECK(!bomb_read_network_state(buffer,sizeof(state),TRUE));client=1;
    CHECK(bomb_read_network_state(buffer,sizeof(state),TRUE));
    for(i=0;i<sizeof(state);i++)CHECK(!bomb_read_network_state(buffer,i,TRUE));
    CHECK(!bomb_read_network_state(buffer,sizeof(state)+1,TRUE));
    bad=good;bad.revision--;memcpy(buffer,&bad,sizeof(state));CHECK(!bomb_read_network_state(buffer,sizeof(state),FALSE));
    bad=good;bad.position[0]+=1;memcpy(buffer,&bad,sizeof(state));CHECK(!bomb_read_network_state(buffer,sizeof(state),FALSE));
#define BAD(field,value) do {bad=good;bad.revision++;bad.field=(value);memcpy(buffer,&bad,sizeof(state));CHECK(!bomb_read_network_state(buffer,sizeof(state),FALSE));}while(0)
    BAD(sites[1][0],(0.0f/0.0f));BAD(sites[1][1],0);BAD(site_count,1);BAD(planted_site,0);
    BAD(game_number,4);BAD(phase,99);BAD(phase_tick,-1);BAD(round_index,7);
    BAD(attack_team,1);BAD(score[0],4);BAD(carrier_slot,128);BAD(carrier_identity,0);
    BAD(position[0],1e30f);BAD(position[1],(0.0f/0.0f));BAD(actor_slot,128);
    BAD(progress,1000);BAD(progress,1);BAD(reason,BOMB_DEFUSED);
#undef BAD
    CHECK(!memcmp(&state,&good,sizeof(state)));
    setup(0);begin();plant();good=state;client=1;
    memcpy(buffer,&good,sizeof(state));CHECK(bomb_read_network_state(buffer,sizeof(state),TRUE));
}
static void test_two_sites_and_bot_recovery(void) {
    real_point3d point;
    int i,side,site;
    struct player_action action={0};
    for(side=0;side<2;side++)for(site=0;site<2;site++) {
        setup(side);players[side+2].network_player_data.machine_index=64;
        players[1-side].network_player_data.machine_index=65;
        players[3-side].network_player_data.machine_index=66;
        begin();CHECK(state.site_count==2&&state.planted_site==-1);
        CHECK(state.sites[1][1]==8&&state.sites[1][0]==(1-side)*20);
        CHECK(marker[0]&&marker[1]&&marker[2]);
        /* Kill the only human attacker after moving away from the spawn.
         * The surviving bot gets the drop goal, picks up, and plants at
         * either site using the ordinary action/update path, with no human. */
        units[side].object.position.x=9;next_tick(NONE,0);
        units[side].object.damage_flags=FLAG(_object_dead_bit);next_tick(NONE,0);
        CHECK(state.carrier_slot==-1&&bomb_bot_committed(player_ids[side+2]));
        CHECK(bomb_bot_goal(player_ids[side+2],&point)&&point.x==9&&point.y==0);
        units[side+2].object.position=point;next_tick(NONE,0);
        CHECK(state.carrier_slot==side+2);
        attack_site=site;CHECK(bomb_bot_goal(player_ids[side+2],&point));
        CHECK(point.x==state.sites[site][0]&&point.y==state.sites[site][1]);
        units[side+2].object.position=point;
        units[side+2].unit.current_weapon_index=2;
        for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(player_ids[side+2],0);
        CHECK(state.phase==BOMB_PLANTED&&state.planted_site==site);
        CHECK(state.position[0]==point.x&&state.position[1]==point.y);
        /* Defenders rotate to the actual planted site, only the chosen
         * bot commits. The other covers instead of racing its teammate. */
        units[1-side].object.position=units[3-side].object.position=point;
        CHECK(bomb_bot_committed(player_ids[1-side]));
        CHECK(!bomb_bot_committed(player_ids[3-side]));
        CHECK(bomb_bot_goal(player_ids[3-side],&point)&&point.y!=state.position[1]);
        for(i=0;i<BOMB_DEFUSE_TICKS;i++) {
            tick++;bomb_player_action(player_ids[3-side],&action);
            bomb_player_action(player_ids[1-side],&action);update();valid();
            if(i<BOMB_DEFUSE_TICKS-1)CHECK(state.actor_slot==1-side);
        }
        CHECK(state.reason==BOMB_DEFUSED&&state.score[1-side]==1);
    }
    /* Defuser death assigns the surviving bot without preserving progress. */
    setup(0);players[1].network_player_data.machine_index=64;players[3].network_player_data.machine_index=65;
    begin();plant();
    for(i=0;i<15;i++)next_tick(player_ids[1],0);
    CHECK(state.progress==15);units[1].object.damage_flags=FLAG(_object_dead_bit);
    next_tick(player_ids[3],0);CHECK(state.actor_slot==3&&state.progress==1);
    /* Reject missing/inaccessible B rather than putting a marker in a wall. */
    setup(0);routes_bad=1;update();CHECK(state.reason==BOMB_ABORTED);valid();
    setup(0);spawns[0].position.y=spawns[1].position.y=spawns[2].position.y=spawns[3].position.y=0;
    update();CHECK(state.reason==BOMB_ABORTED);valid();
    /* Client accepts the host's sites without choosing its own map geometry. */
    setup(0);begin();client=1;map_checked=0;routes_bad=1;
    CHECK(map_check());valid();
}
static void test_callouts(void) {
    byte buffer[sizeof(state)];
    setup(0);begin();CHECK(audio[0]==0&&audio[1]==0&&audio[2]==0&&audio[3]==1);
    goals();CHECK(audio[3]==1);
    plant();CHECK(audio[0]==1);goals();goals();next_tick(NONE,0);CHECK(audio[0]==1);
    bomb_write_network_state(buffer,sizeof(buffer));
    announced_start=announced_plant=announced_result=-1;memset(audio,0,sizeof(audio));client=1;
    CHECK(bomb_read_network_state(buffer,sizeof(buffer),TRUE));CHECK(audio[0]==1);
    CHECK(bomb_read_network_state(buffer,sizeof(buffer),FALSE));CHECK(audio[0]==1);
    client=0;tick=state.phase_tick+BOMB_FUSE_TICKS;update();CHECK(audio[1]==1&&audio[2]==0);
    goals();CHECK(audio[1]==1);
    setup(0);begin();plant();kill_side(1);next_tick(NONE,0);CHECK(audio[0]==1&&audio[1]==1);
    setup(0);begin();kill_side(0);next_tick(NONE,0);CHECK(audio[0]==0&&audio[2]==1);
    setup(0);begin();plant();
    for(int i=0;i<BOMB_DEFUSE_TICKS;i++)next_tick(player_ids[1],1);
    CHECK(audio[6]==1&&audio[2]==0);goals();CHECK(audio[6]==1);
    setup(0);map_bad=1;update();goals();CHECK(audio[0]==0&&audio[1]==0&&audio[2]==0);
}
static void patrol_setup(int bots) {
    int i;
    setup(0);
    for(i=1;i<TEST_PLAYERS;i++) {player_ids[i]=unit_ids[i]=NONE;}
    for(i=1;i<=bots;i++) {
        player_ids[i]=0x10000+i;unit_ids[i]=200+i;
        players[i].team_index=1;players[i].network_player_data.machine_index=63+i;
        players[i].network_player_data.player_list_index=i;
        units[i].object.position=anchors[1];units[i].object.position.x=20;
        arm(i);
    }
    begin();
}
static void test_patrols(void) {
    int n,rotation,i,patrols,guards[2],calls,selected;
    real_point3d point,old;
    for(n=0;n<=127;n++) {
        CHECK(bomb_patrol_count(n)==(n<3?0:n<6?1:2));
        if(n>=2)CHECK(n-bomb_patrol_count(n)>=2);
    }
    for(n=1;n<=9;n++)for(rotation=0;rotation<n;rotation++) {
        patrol_setup(n);patrol_rotation=rotation;
        patrols=guards[0]=guards[1]=0;
        for(i=1;i<=n;i++) {
            CHECK(bomb_bot_goal(player_ids[i],&point));
            if(point.y==20)patrols++;
            else guards[cover_center.y==0?0:1]++;
        }
        CHECK(patrols==bomb_patrol_count(n));
        if(n>=2)CHECK(guards[0]>0&&guards[1]>0);
    }
    patrol_setup(9);patrol_rotation=0;
    selected=1;CHECK(bomb_bot_goal(player_ids[selected],&old));CHECK(old.y==20);
    calls=patrol_calls;
    for(i=0;i<40;i++) {tick++;CHECK(bomb_bot_goal(player_ids[selected],&point));CHECK(point.x==old.x&&point.y==old.y);}
    CHECK(patrol_calls==calls); /* no per-frame target jitter or route search */
    units[selected].object.position=old;
    CHECK(bomb_bot_goal(player_ids[selected],&point));CHECK(patrol_calls==calls+1&&point.x!=old.x);
    old=point;tick+=301;
    CHECK(bomb_bot_goal(player_ids[selected],&point));CHECK(point.x!=old.x);
    /* A missing route falls back to a site guard, with a bounded retry. */
    patrol_missing=1;patrol_units[selected]=NONE;calls=patrol_calls;
    CHECK(bomb_bot_goal(player_ids[selected],&point));CHECK(point.y!=20&&patrol_calls==calls+1);
    for(i=0;i<20;i++){tick++;CHECK(bomb_bot_goal(player_ids[selected],&point));}
    CHECK(patrol_calls==calls+1);
    /* Planting recalls all patrols to the actual bomb site. */
    patrol_missing=0;state.phase=BOMB_PLANTED;state.planted_site=1;
    state.carrier_slot=-1;state.carrier_identity=0;calls=patrol_calls;
    for(i=1;i<=9;i++){CHECK(bomb_bot_goal(player_ids[i],&point));CHECK(point.y!=20);}
    CHECK(patrol_calls==calls);
    /* Losing defenders reduces patrols, leaving guards at both sites. */
    patrol_setup(6);units[1].object.damage_flags=FLAG(_object_dead_bit);
    patrols=guards[0]=guards[1]=0;
    for(i=2;i<=6;i++) {
        CHECK(bomb_bot_goal(player_ids[i],&point));
        if(point.y==20)patrols++;else guards[cover_center.y==0?0:1]++;
    }
    CHECK(patrols==1&&guards[0]>0&&guards[1]>0);
    /* Attackers still carry to the objective, never take a patrol role. */
    calls=patrol_calls;CHECK(bomb_bot_goal(player_ids[0],&point));CHECK(patrol_calls==calls);
}
static void test_physical_bomb_and_carrier_death(void) {
    struct player_action action={0};
    real_point3d point;
    int i;
    setup(0);begin();
    CHECK(BOMB_PLANT_TICKS==5*30);
    CHECK(units[0].unit.weapon_object_indices[0]==1000 && units[0].unit.weapon_object_indices[1]==2000);
    CHECK(bomb_weapon_is_bomb(units[0].unit.weapon_object_indices[2]));
    CHECK(units[0].unit.current_weapon_index==0);
    CHECK(allow_pick_up(unit_ids[0],bomb_object) && !allow_pick_up(unit_ids[1],bomb_object));
    CHECK(allow_pick_up(unit_ids[1],units[1].unit.weapon_object_indices[0]));
    /* Human X holds ready the physical skull before counting the plant. */
    units[0].object.position=anchors[1];
    next_tick(player_ids[0],1);
    CHECK(units[0].unit.current_weapon_index==2 && state.progress==0);
    for(i=0;i<149;i++)next_tick(player_ids[0],1);
    CHECK(state.progress==149 && state.phase==BOMB_ACTIVE && audio[0]==0);
    /* Death immediately before completion drops, without a planted callout.
     * A teammate recovering at the same spot gets no inherited progress. */
    units[0].object.damage_flags=FLAG(_object_dead_bit);
    units[2].object.position=units[0].object.position;
    next_tick(player_ids[0],1);
    CHECK(state.phase==BOMB_ACTIVE && state.carrier_slot==2 && state.progress==0 && audio[0]==0);
    CHECK(units[0].unit.weapon_object_indices[2]==NONE && bomb_unit==unit_ids[2]);
    units[2].unit.current_weapon_index=2;
    for(i=0;i<149;i++)next_tick(player_ids[2],1);
    CHECK(state.phase==BOMB_ACTIVE && state.progress==149 && audio[0]==0);
    next_tick(player_ids[2],1);CHECK(state.phase==BOMB_PLANTED && audio[0]==1 && bomb_unit==NONE);
    CHECK(units[2].unit.weapon_object_indices[2]==NONE && bomb_weapon_is_bomb(bomb_object));
    /* Selected skull actions cannot fire, melee, grenade or pick up guns. */
    setup(0);begin();units[0].unit.current_weapon_index=2;
    action.desired_weapon_index=2;action.control_flags=~0U;action.primary_trigger=1;
    CHECK(!bomb_player_action(player_ids[0],&action));
    CHECK(!(action.control_flags&(UNIT_CONTROL_GUNNER_MASK|FLAG(_unit_control_use_equipment_bit)|
        FLAG(_unit_control_swap_weapons_bit)|FLAG(_unit_control_action_bit))) && action.primary_trigger==0);
    /* Moving, deselecting, release, leaving the site all reset a real hold. */
    units[0].object.position=anchors[1];
    for(i=0;i<15;i++)next_tick(player_ids[0],1);
    action.desired_weapon_index=2;action.control_flags=FLAG(_unit_control_action_bit);action.throttle.i=1;
    tick++;bomb_player_action(player_ids[0],&action);update();CHECK(state.progress==0);
    for(i=0;i<15;i++)next_tick(player_ids[0],1);
    action.throttle.i=0;action.desired_weapon_index=0;action.control_flags=FLAG(_unit_control_action_bit);
    tick++;bomb_player_action(player_ids[0],&action);update();CHECK(state.progress==0);
    for(i=0;i<15;i++)next_tick(player_ids[0],1);
    next_tick(player_ids[0],0);CHECK(state.progress==0);
    for(i=0;i<15;i++)next_tick(player_ids[0],1);
    units[0].object.position=anchors[0];next_tick(player_ids[0],1);CHECK(state.progress==0);
    /* A dropped bomb assigns just one recovery bot; others advance to
     * separate site cover rather than gathering around the body. */
    patrol_setup(6);
    for(i=2;i<=6;i+=2)players[i].team_index=round_team[i]=0;
    units[0].object.position.x=9;next_tick(NONE,0);
    units[0].object.damage_flags=FLAG(_object_dead_bit);next_tick(NONE,0);
    CHECK(state.carrier_slot==-1 && state.phase==BOMB_ACTIVE && audio[0]==0);
    CHECK(bomb_bot_committed(player_ids[2]));
    CHECK(bomb_bot_goal(player_ids[2],&point) && point.x==9 && point.y==0);
    for(i=4;i<=6;i+=2) {
        CHECK(!bomb_bot_committed(player_ids[i]));
        CHECK(bomb_bot_goal(player_ids[i],&point));
        CHECK(point.x!=9 || point.y!=0);
    }
    /* Missing physical assets fail clearly, never leave an invisible bomb. */
    setup(0);skull_missing=1;update();tick+=BOMB_STAGE_TICKS;update();
    CHECK(state.phase==BOMB_FINISHED && state.reason==BOMB_ABORTED && audio[0]==0);
    setup(0);skull_creation_failed=1;update();tick+=BOMB_STAGE_TICKS;update();
    CHECK(state.phase==BOMB_FINISHED && state.reason==BOMB_ABORTED && audio[0]==0);
}
static void test_opening_carrier_pool(void) {
    int side,pick,i,calls;
    byte packet[sizeof(state)];
    for(side=0;side<2;side++)for(pick=0;pick<2;pick++) {
        setup(side);players[side+2].network_player_data.machine_index=64;
        /* The only selection occurs at the end of staging, not every tick. */
        update();calls=random_calls;tick++;update();CHECK(random_calls==calls);
        next_random=pick;tick+=BOMB_STAGE_TICKS;update();valid();
        CHECK(state.phase==BOMB_ACTIVE && state.carrier_slot==side+2*pick);
        CHECK(state.carrier_identity==bomb_identity(player_ids[side+2*pick]));
        CHECK(bomb_unit==unit_ids[side+2*pick]);
        CHECK(bomb_weapon_is_bomb(units[side+2*pick].unit.weapon_object_indices[2]));
        if(pick) {
            /* A bot starts with the bomb while the human stays alive,
             * selects it at either site, and completes its own plant. */
            real_point3d point;
            attack_site=side;CHECK(bomb_bot_goal(player_ids[side+2],&point));
            units[side+2].object.position=point;
            next_tick(player_ids[side+2],0);CHECK(units[side+2].unit.current_weapon_index==2);
            for(i=0;i<BOMB_PLANT_TICKS;i++)next_tick(player_ids[side+2],0);
            CHECK(state.phase==BOMB_PLANTED && state.planted_site==side && audio[0]==1);
            CHECK(living(&players[side])!=NULL);
        }
    }
    /* Every slot in a mixed team is selectable: humans, remote players
     * and bots. No machine/host/iteration-order preference. */
    for(pick=0;pick<TEST_PLAYERS-1;pick++) {
        setup(0);
        for(i=0;i<TEST_PLAYERS;i++) {
            player_ids[i]=0x10000+i;unit_ids[i]=200+i;
            players[i].team_index=i==TEST_PLAYERS-1?1:0;
            players[i].network_player_data.machine_index=i%2?64+i:i;
            players[i].network_player_data.player_list_index=i;
            memset(units[i].unit.weapon_object_indices,0xff,sizeof(units[i].unit.weapon_object_indices));
            arm(i);
        }
        next_random=pick;begin();
        CHECK(state.carrier_slot==pick && bomb_unit==unit_ids[pick]);
        /* Clients take the chosen carrier from the host without any draw. */
        CHECK(bomb_write_network_state(packet,sizeof(packet))==sizeof(packet));
        calls=random_calls;client=1;CHECK(bomb_read_network_state(packet,sizeof(packet),TRUE));
        tick++;update();CHECK(random_calls==calls && state.carrier_slot==pick);
    }
    /* A different human can also receive and plant the opening bomb
     * while the first human remains alive. */
    setup(0);next_random=1;begin();CHECK(state.carrier_slot==2);
    CHECK(!bots_machine_is_bot(players[2].network_player_data.machine_index));
    plant();CHECK(living(&players[0])!=NULL && state.phase==BOMB_PLANTED);
    /* Quitters and invalid teams are not part of the draw. */
    setup(0);players[0].quit_out_of_game=1;players[2].network_player_data.machine_index=64;
    begin();CHECK(state.carrier_slot==2);
    setup(0);players[0].team_index=2;begin();CHECK(state.carrier_slot==2);
    /* Repeated game updates must not reroll an active carrier. */
    setup(0);next_random=1;begin();calls=random_calls;
    for(i=0;i<30;i++)next_tick(NONE,0);
    CHECK(state.carrier_slot==2 && random_calls==calls);
}
int main(void) {
    test_opening_carrier_pool();
    test_physical_bomb_and_carrier_death();
    test_deferred_skull_deletion();test_unchanged_weapon_request();
    test_patrols();test_callouts();test_two_sites_and_bot_recovery();test_rounds();test_interactions();test_drop_roster_and_abort();test_series();test_wire();
    printf("PASS Bomb Run native engine: %d checks\n",checks);return 0;
}
