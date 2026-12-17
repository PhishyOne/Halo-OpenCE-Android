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
#include <math.h>

typedef int boolean;
typedef unsigned char byte;
typedef unsigned short word;
typedef float real;
typedef union real_point3d { struct { real x,y,z; }; real n[3]; } real_point3d;
#define TRUE 1
#define FALSE 0
#define NONE (-1L)
#define MAX(a,b) ((a)>(b)?(a):(b))
#define MIN(a,b) ((a)<(b)?(a):(b))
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
#define _game_mode_vip 4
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
    struct { real_point3d position; float maximum_shield_vitality,shield_vitality; unsigned int damage_flags; } object;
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
    struct { long lives,score_to_win; int odd_man_out; unsigned int flags; } universal_variant;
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
static struct unit_seat seats_def[3];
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
static long config_integer(const char *name) {(void)name;return 0;}
static int usnprintf(wchar_t *buf,int n,const wchar_t *fmt,...) {(void)fmt;wcsncpy(buf,L"TEST",n);return 4;}
static int usprintf(wchar_t *buf,const wchar_t *fmt,...) {va_list ap;int n;va_start(ap,fmt);n=vswprintf(buf,32,fmt,ap);va_end(ap);return n;}
static boolean base_init(void) {base_inits++;return TRUE;}
static boolean normal_pickup(long u,long w) {(void)u;(void)w;return TRUE;}
#include "vip_policy.h"
static struct { unsigned char reserved[1]; } test_options;
#define game_variant_options_get() (&test_options)
static int random_pick,random_calls;
static short local_random_range(short lo,short hi) {
    CHECK(lo==0&&hi>0);random_calls++;return (short)(random_pick%hi);
}
static int route_calls,route_blocked,support_blocked,bend;
static int screen,cover_blocked,bad_floor,bad_detour;
static boolean bots_vip_floor(real_point3d const *p,real_point3d *ground) {
    *ground=*p;
    if(bad_floor)ground->z-=3;
    return TRUE;
}
static boolean bots_vip_screened(real_point3d const *from,real_point3d const *to) {
    if(to->x<7) return FALSE;
    return (screen==1 && from->x<1) || screen==2 || (screen==3 && from->y>1);
}
static boolean bots_objective_route_steps(real_point3d const *start,real_point3d const *goal,
        real spacing,short count,boolean require_complete,real_point3d *points) {
    int i;
    real dx=goal->x-start->x,dy=goal->y-start->y,dz=goal->z-start->z;
    real length=sqrtf(dx*dx+dy*dy+dz*dz);
    route_calls++;
    CHECK(require_complete==(spacing==8.0f || spacing==1.0f));
    if(spacing==1.0f && cover_blocked) return FALSE;
    if(route_blocked || (support_blocked && spacing==8.0f)) return FALSE;
    for(i=0;i<count;i++) {
        real f=length>0?MIN(1.0f,spacing*(i+1)/length):0;
        points[i].x=start->x+dx*f;points[i].y=start->y+dy*f;points[i].z=start->z+dz*f;
        if(bad_detour && spacing==1.0f && i==0)points[i].x=3;
        if(bend && spacing==2.0f) {points[i].x=start->x;points[i].y=start->y+spacing*(i+1);}
    }
    return TRUE;
}
#include "vip_impl.inc"

static void arm(int i) {
    int j;
    units[i].object.damage_flags=0;units[i].object.maximum_shield_vitality=1;
    units[i].object.shield_vitality=1;
    units[i].unit.player_index=player_ids[i];units[i].unit.equipment_object_index=88;
    units[i].unit.primary_trigger=1.0f;units[i].unit.control_flags=~0u;
    units[i].unit.grenade_counts[0]=units[i].unit.grenade_counts[1]=4;
    for(j=0;j<MAXIMUM_WEAPONS_PER_UNIT;j++) units[i].unit.weapon_object_indices[j]=88+j;
    players[i].unit_index=unit_ids[i];
}
static void setup(int number) {
    int i;
    memset(players,0,sizeof(players));memset(units,0,sizeof(units));
    memset(&variant,0,sizeof(variant));memset(&slayer,0,sizeof(slayer));
    memset(flags,0,sizeof(flags));memset(spawns,0,sizeof(spawns));
    memset(marker,0,sizeof(marker));memset(seats_def,0,sizeof(seats_def));
    screen=cover_blocked=bad_floor=bad_detour=0;
    random_pick=random_calls=0;
    route_calls=route_blocked=support_blocked=bend=0;
    client=map_bad=game_over=tick=kills=deletes=base_inits=0;game_number=number;mode=_game_mode_vip;
    flags[1].position.x=20.0f;
    map.netgame_flags.count=2;map.netgame_flags.address=flags;
    seats_def[0].flags=FLAG(_unit_seat_driver_bit);seats_def[1].flags=FLAG(_unit_seat_gunner_bit);
    vehicle_def.unit.seats.count=3;vehicle_def.unit.seats.address=seats_def;
    for(i=0;i<4;i++) {
        player_ids[i]=0x10000+i;unit_ids[i]=200+i;
        players[i].team_index=i%2;players[i].network_player_data.machine_index=i;
        players[i].network_player_data.player_list_index=i;
        swprintf(players[i].network_player_data.name,32,L"Spartan%d",i);
        units[i].object.position.x=(i%2)*20.0f;
        spawns[i].team_index=i%2;spawns[i].game_types[0]=game_engine_ctf;
        arm(i);
    }
    variant.universal_variant.score_to_win=VIP_WINS;
    slayer.initialize_for_new_map=base_init;slayer.allow_pick_up=normal_pickup;
    CHECK(vip_engine_get(&slayer)->initialize_for_new_map());
    CHECK(base_inits==1&&state.phase==VIP_WAITING&&vip_staging());
}
static void advance(int n) {tick=n;engine.update();}
static void start_first(void) {advance(1);advance(91);CHECK(state.phase==VIP_ACTIVE);}
static void new_lives(void) {int i;for(i=0;i<4;i++){unit_ids[i]+=100;arm(i);units[i].object.position.x=(i%2)*20.0f;}}

static void escort_decisions(void) {
    real_point3d goal;
    int i,calls;
    setup(0);start_first();
    players[2].network_player_data.machine_index=64;
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==0&&vip_bot_waiting(player_ids[0]));
    CHECK(vip_bot_goal(player_ids[2],&goal)&&goal.x==6); /* leader, not VIP's feet */
    calls=route_calls;
    for(i=0;i<100;i++) CHECK(vip_bot_goal(player_ids[2],&goal));
    CHECK(route_calls==calls); /* no search per escort per frame */
    units[2].object.position.x=5;tick+=30;
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==2&&!vip_bot_waiting(player_ids[0]));
    CHECK(escort.support==player_ids[2]&&route_calls==calls+2);
    units[2].object.damage_flags|=FLAG(_object_dead_bit);
    CHECK(vip_bot_waiting(player_ids[0])); /* support death invalidates cached advance immediately */
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==0);
    tick+=119;CHECK(vip_bot_waiting(player_ids[0]));
    tick+=30;CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==2&&!vip_bot_waiting(player_ids[0]));
    tick+=30;CHECK(vip_bot_waiting(player_ids[0])); /* short fallback, not permanent release */

    setup(0);start_first();units[2].object.position.x=5;support_blocked=1;
    CHECK(vip_bot_waiting(player_ids[0])); /* nearby behind a wall isn't support */
    CHECK(route_calls==2);
    tick+=30;support_blocked=0;units[2].object.position.z=6;
    CHECK(vip_bot_waiting(player_ids[0])); /* another floor */
    units[2].object.position.z=0;players[2].quit_out_of_game=1;tick+=30;
    CHECK(vip_bot_waiting(player_ids[0]));
    players[2].quit_out_of_game=0;
    players[2].team_index=1;tick+=30;CHECK(vip_bot_waiting(player_ids[0]));
    players[2].team_index=0;units[2].object.position.x=-5;tick+=29;
    CHECK(vip_bot_waiting(player_ids[0])); /* escort behind doesn't authorize rushing */

    setup(0);start_first();bend=1;units[2].object.position.x=0;units[2].object.position.y=5;
    CHECK(vip_bot_goal(player_ids[2],&goal)&&goal.x==0&&goal.y==6);
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==0&&goal.y==2);
    setup(0);start_first();route_blocked=1;
    CHECK(vip_bot_waiting(player_ids[0]));
    CHECK(vip_bot_goal(player_ids[2],&goal)&&goal.x==0);
    calls=route_calls;
    for(i=0;i<10;i++) CHECK(vip_bot_waiting(player_ids[0]));
    CHECK(route_calls==calls); /* failure is cached too */

    setup(0);start_first();units[0].object.position.x=19;units[2].object.position.x=20;
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==20&&!vip_bot_waiting(player_ids[0]));
    setup(0);start_first();units[2].object.position.x=5;
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==2); /* human escort counts */
    units[2].object.damage_flags|=FLAG(_object_dead_bit);player_ids[2]+=0x10000;unit_ids[2]+=100;
    arm(2);units[2].object.position.x=0;
    CHECK(vip_bot_waiting(player_ids[0])); /* reused slot/unit isn't the old support */
    client=1;CHECK(!vip_bot_goal(player_ids[0],&goal));
    setup(1);start_first();
    CHECK(escort.vip==NONE); /* prior round/map plan cannot leak */
    setup(0);start_first();
    for(i=1;i<4;i++) {players[i].team_index=0;players[i].network_player_data.machine_index=63+i;}
    CHECK(vip_bot_goal(player_ids[1],&goal)&&goal.x==6);
    CHECK(vip_bot_goal(player_ids[2],&goal)&&goal.x==4);
    CHECK(vip_bot_goal(player_ids[3],&goal)&&goal.x==2);
}

static void guarded_start(void) {
    setup(0);
    players[0].network_player_data.machine_index=64;
    players[2].network_player_data.machine_index=65;
    units[2].object.position.x=5.0f;
    units[1].object.position.x=8.0f;
    start_first();
    CHECK(state.vip_slot==0);
}
static void contact(int scout,int enemy) {
    vip_bot_sighting(player_ids[scout],player_ids[enemy],&units[enemy].object.position);
}
static void danger_decisions(void) {
    real_point3d goal;
    int i,calls;
    guarded_start();
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==2);
    contact(2,1);tick+=6;
    CHECK(vip_bot_waiting(player_ids[0])&&vip_bot_evading(player_ids[0]));
    CHECK(vip_bot_goal(player_ids[2],&goal)&&goal.x==6);
    units[1].object.position.x=-8; /* unseen movement must not move the report */
    tick+=12;CHECK(vip_bot_waiting(player_ids[0]));
    tick+=30;CHECK(!vip_bot_waiting(player_ids[0]));
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==2);
    contact(0,1);tick+=6;CHECK(!vip_bot_waiting(player_ids[0])); /* moving away */
    guarded_start();units[2].object.position.x=0;
    for(i=0;i<40;i++) {
        contact(0,1);
        CHECK(vip_bot_waiting(player_ids[0])); /* including the four-second solo leg */
        tick+=6;
    }
    guarded_start();screen=1;contact(2,1);
    CHECK(vip_bot_waiting(player_ids[0])); /* hidden here, exposed round the corner */
    screen=2;tick+=6;CHECK(!vip_bot_waiting(player_ids[0])); /* solid wall across both */
    guarded_start();screen=3;contact(0,1);
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.y>1.0f&&!vip_bot_waiting(player_ids[0]));
    calls=route_calls;
    for(i=0;i<100;i++) CHECK(vip_bot_goal(player_ids[0],&goal));
    CHECK(calls==route_calls);
    units[0].object.position=goal;tick+=6;
    CHECK(vip_bot_waiting(player_ids[0]));
    guarded_start();screen=3;contact(0,1);cover_blocked=1;
    CHECK(vip_bot_waiting(player_ids[0])&&route_calls==4);
    guarded_start();screen=3;contact(0,1);bad_floor=1;
    CHECK(vip_bot_waiting(player_ids[0])&&route_calls==2);
    guarded_start();screen=3;contact(0,1);bad_detour=1;
    CHECK(vip_bot_waiting(player_ids[0]));
    guarded_start();units[1].object.position.x=3;contact(0,1);
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x<-1.0f);
    units[3].object.position.x=-3;contact(2,3);tick+=6;
    CHECK(vip_bot_waiting(player_ids[0])); /* previous retreat no longer clear */
    guarded_start();vip_bot_hurt(player_ids[0]);
    CHECK(vip_bot_waiting(player_ids[0]));
    tick+=24;CHECK(!vip_bot_waiting(player_ids[0]));
    contact(2,1);vip_bot_hurt(player_ids[0]);
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x<-1.0f);
    guarded_start();contact(2,1);units[1].object.damage_flags=FLAG(_object_dead_bit);
    CHECK(!vip_bot_waiting(player_ids[0]));
    guarded_start();contact(0,1);unit_ids[1]++;arm(1);
    CHECK(!vip_bot_waiting(player_ids[0]));
    guarded_start();units[2].object.position.x=11;contact(2,1);
    units[2].object.position.x=5;contact(0,2);contact(3,1);
    CHECK(!vip_bot_waiting(player_ids[0])); /* far scout, ally, opposite team */
    guarded_start();contact(0,1);CHECK(vip_bot_waiting(player_ids[0]));
    guarded_start();CHECK(!vip_bot_waiting(player_ids[0])); /* round reset */
    client=1;contact(0,1);client=0;tick+=6;
    CHECK(!vip_bot_waiting(player_ids[0]));
    /* Exercise the actual round objective after a temporary obstruction. */
    guarded_start();contact(2,1);CHECK(vip_bot_waiting(player_ids[0]));
    for(i=0;i<15 && state.phase==VIP_ACTIVE;i++) {
        advance(tick+30);
        if(state.phase!=VIP_ACTIVE) break;
        if(!vip_bot_waiting(player_ids[0])) {
            CHECK(vip_bot_goal(player_ids[0],&goal));
            units[0].object.position=goal;
            units[2].object.position.x=MIN(20,goal.x+5);
        }
    }
    CHECK(state.reason==VIP_EXTRACTED&&state.score[0]==1);
}

int main(void) {
    struct distributed_vip_state first, later, bad;
    real_point3d goal;
    escort_decisions();
    danger_decisions();
    setup(0);
    CHECK(engine.allow_pick_up(unit_ids[0],99)); /* ordinary initial loadout still permitted */
    start_first();
    CHECK(state.vip_slot==0&&state.escort_team==0);
    CHECK(vip_player_is_vip(player_ids[0])&&!vip_player_is_vip(player_ids[1]));
    CHECK(units[0].object.shield_vitality==3.0f&&units[0].unit.grenade_counts[0]==0&&units[0].unit.grenade_counts[1]==0);
    CHECK(units[0].unit.weapon_object_indices[0]==NONE&&units[0].unit.equipment_object_index==NONE);
    CHECK(units[1].unit.weapon_object_indices[0]!=NONE&&units[1].unit.grenade_counts[0]==4);
    CHECK(!engine.allow_pick_up(unit_ids[0],99)&&engine.allow_pick_up(unit_ids[1],99));
    CHECK(!vip_allow_passenger(unit_ids[0],unit_ids[1],0));
    CHECK(!vip_allow_passenger(unit_ids[0],unit_ids[1],1));
    CHECK(vip_allow_passenger(unit_ids[0],unit_ids[1],2));
    CHECK(!vip_allow_passenger(unit_ids[0],unit_ids[1],99));
    test_options.reserved[0]=1;goals();CHECK(marker[1]&&!marker[2]);
    test_options.reserved[0]=0;goals();CHECK(marker[1]&&marker[2]);
    CHECK(vip_bot_goal(player_ids[0],&goal)&&goal.x==0.0f&&vip_bot_waiting(player_ids[0]));
    CHECK(vip_bot_goal(player_ids[1],&goal)&&goal.x==0.0f);
    CHECK(marker[0]&&marker[1]&&marker[2]);
    units[0].object.shield_vitality=.4f;units[0].unit.grenade_counts[1]=2;advance(92);
    CHECK(units[0].object.shield_vitality==.4f&&units[0].unit.grenade_counts[1]==0);
    CHECK(vip_write_network_state((byte*)&first,sizeof(first))==44);
    CHECK(vip_write_network_state((byte*)&first,43)==0);
    CHECK(vip_state_valid(&first,0,0,128,VIP_WINS));
    CHECK(!vip_state_valid(&first,1,0,128,VIP_WINS));
    bad=first;bad.vip_slot=128;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    bad=first;bad.vip_identity=0;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    bad=first;bad.score[0]=2;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    bad=first;bad.escort_team=1;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    /* Extraction is a real 3D zone, not just the XY coordinate. */
    units[0].object.position=flags[1].position;units[0].object.position.z=3.0f;advance(93);
    CHECK(state.phase==VIP_ACTIVE);
    units[0].object.position.z=0;advance(94);
    CHECK(state.phase==VIP_INTERMISSION&&state.score[0]==1&&state.score[1]==0&&!game_over);
    engine.player_killed_player(player_ids[1],0,player_ids[0],0);
    CHECK(state.score[0]==1&&state.score[1]==0); /* late death cannot double award */
    advance(184);CHECK(state.phase==VIP_WAITING&&state.round_index==1&&state.escort_team==1);
    CHECK(kills==4&&deletes==2&&vip_staging());
    advance(280);CHECK(state.phase==VIP_WAITING); /* old bodies are not valid spawns */
    new_lives();advance(281);advance(371);
    CHECK(state.phase==VIP_ACTIVE&&state.vip_slot==1);
    CHECK(units[0].unit.weapon_object_indices[0]!=NONE&&units[1].unit.weapon_object_indices[0]==NONE);
    engine.player_killed_player(player_ids[0],0,player_ids[1],0);
    CHECK(state.phase==VIP_INTERMISSION&&state.score[0]==1&&state.score[1]==0&&!game_over);
    advance(470);new_lives();advance(471);advance(561);
    CHECK(state.phase==VIP_ACTIVE&&state.escort_team==0);
    units[state.vip_slot].object.position=flags[1].position;advance(562);
    CHECK(state.phase==VIP_INTERMISSION&&state.score[0]==2&&state.score[1]==0&&!game_over);
    advance(652);new_lives();advance(653);advance(743);
    CHECK(state.phase==VIP_ACTIVE&&state.escort_team==1);
    engine.player_killed_player(player_ids[0],0,player_ids[1],0);
    CHECK(state.score[0]==2&&state.score[1]==0);
    advance(833);new_lives();advance(834);advance(924);
    CHECK(state.phase==VIP_ACTIVE&&state.escort_team==0);
    units[state.vip_slot].object.position=flags[1].position;advance(925);
    CHECK(state.phase==VIP_FINISHED&&state.score[0]==3&&state.score[1]==0&&game_over==1);
    CHECK(engine.did_player_win(player_ids[0])==TRUE&&engine.did_player_win(player_ids[1])==FALSE);
    CHECK(engine.get_player_score(player_ids[0],_get_score_team)==3);
    CHECK(vip_write_network_state((byte*)&later,sizeof(later))==44);
    CHECK(vip_state_valid(&later,0,first.revision,128,VIP_WINS));
    /* Client cannot score locally, accepts only the host's valid state. */
    setup(0);client=1;
    CHECK(vip_read_network_state((byte*)&first,sizeof(first),TRUE));
    CHECK(vip_player_is_vip(player_ids[0]));
    units[0].object.position=flags[1].position;advance(8000);
    CHECK(state.phase==VIP_ACTIVE&&!game_over);
    CHECK(vip_read_network_state((byte*)&later,sizeof(later),FALSE));
    CHECK(!vip_read_network_state((byte*)&first,sizeof(first),FALSE)); /* stale */
    bad=later;bad.score[0]=0;bad.score[1]=2;
    CHECK(!vip_read_network_state((byte*)&bad,sizeof(bad),FALSE)); /* conflicting revision */
    CHECK(!vip_read_network_state((byte*)&later,43,FALSE));
    /* Departure, even after replacement of the seat, loses this round. */
    setup(0);start_first();players[0].quit_out_of_game=1;advance(100);
    CHECK(state.phase==VIP_INTERMISSION&&state.score[0]==0&&state.score[1]==0);
    setup(0);start_first();unit_ids[0]+=100;arm(0);advance(100);
    CHECK(state.phase==VIP_INTERMISSION&&state.score[0]==0&&state.score[1]==0);
    setup(0);start_first();advance(91+VIP_ROUND_TICKS);
    CHECK(state.phase==VIP_INTERMISSION&&state.reason==VIP_TIMEOUT&&state.score[0]==0&&state.score[1]==0);
    bad=state;bad.score[0]=1;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    bad=state;bad.score[1]=1;CHECK(!vip_state_valid(&bad,0,0,128,VIP_WINS));
    setup(0);start_first();players[1].quit_out_of_game=players[3].quit_out_of_game=1;advance(100);
    CHECK(state.reason==VIP_DEFENDERS_LEFT&&state.score[0]==0&&state.score[1]==0);
    setup(0);map_bad=1;advance(1);
    CHECK(state.phase==VIP_FINISHED&&state.reason==VIP_ABORTED&&game_over==1);
    CHECK(engine.did_player_win(player_ids[0])==NONE);
    setup(0);players[1].quit_out_of_game=players[3].quit_out_of_game=1;advance(1);advance(VIP_WAIT_LIMIT);
    CHECK(state.phase==VIP_FINISHED&&state.reason==VIP_ABORTED);
    setup(1);start_first();CHECK(state.escort_team==1&&state.vip_slot==1);
    /* Every eligible index can win: human first, human second, mixed bots,
     * and both teams. Randomness is consumed only at the host's round start. */
    for(int side=0;side<2;side++)for(int pick=0;pick<2;pick++)for(int bots=0;bots<3;bots++) {
        setup(side);random_pick=pick;
        if(bots>0)players[side].network_player_data.machine_index=64;
        if(bots>1)players[side+2].network_player_data.machine_index=65;
        advance(1);CHECK(random_calls==0);
        advance(50);CHECK(random_calls==0);
        advance(91);CHECK(state.phase==VIP_ACTIVE&&state.vip_slot==side+2*pick&&random_calls==1);
        advance(92);CHECK(random_calls==1);
    }
    setup(0);players[2].quit_out_of_game=1;random_pick=99;start_first();CHECK(state.vip_slot==0);
    setup(0);client=1;advance(1);advance(91);CHECK(random_calls==0&&state.phase==VIP_WAITING);
    setup(0);players[0].network_player_data.machine_index=64;start_first();CHECK(state.vip_slot==0);
    setup(0);players[0].network_player_data.machine_index=64;players[2].network_player_data.machine_index=65;
    start_first();CHECK(state.vip_slot==0&&vip_bot_goal(player_ids[0],&goal));
    CHECK(vip_round_outcome(0,1,1,VIP_ROUND_TICKS)==VIP_LOST);
    CHECK(vip_round_outcome(1,1,1,VIP_ROUND_TICKS)==VIP_EXTRACTED);
    CHECK(vip_round_outcome(1,0,1,1)==VIP_NONE);
    /* Every five-attempt outcome, both starting sides, including scoreless ties.
     * Exercise real serialization after zero-point rounds on every transition. */
    for(int game=0;game<2;game++)for(int outcomes=0;outcomes<1024;outcomes++){
        struct distributed_vip_state series={0};
        int expected[2]={0,0}, encoded=outcomes;
        series.game_number=game;series.escort_team=game;series.vip_slot=-1;
        for(int round=0;round<5;round++){
            int reason=VIP_EXTRACTED+(encoded&3);encoded>>=2;
            CHECK(series.round_index==round&&series.escort_team==((game+round)&1));
            CHECK(vip_state_valid(&series,game,0,128,VIP_WINS));
            CHECK(vip_start_round(&series,round,0,1));
            if(reason==VIP_EXTRACTED)expected[series.escort_team]++;
            CHECK(vip_end_round(&series,round,reason,VIP_WINS));
            CHECK(series.score[0]==expected[0]&&series.score[1]==expected[1]);
            CHECK(vip_state_valid(&series,game,0,128,VIP_WINS));
            CHECK(!vip_end_round(&series,round,reason,VIP_WINS)); /* duplicate callbacks cannot score */
            if(series.phase==VIP_FINISHED){
                CHECK(expected[series.escort_team]==VIP_WINS&&!vip_next_round(&series,round));
                break;
            }
            CHECK(series.phase==VIP_INTERMISSION);
            CHECK(vip_next_round(&series,round)&&vip_state_valid(&series,game,0,128,VIP_WINS));
        }
        state=series;
        CHECK(engine.did_player_win(player_ids[0])==
            (series.phase==VIP_FINISHED?expected[0]>expected[1]:NONE));
    }
    /* Failed escorts can continue beyond five attempts. Only extraction
     * reaches the configurable target; exercise 1, 3, 5 and the upper bound. */
    for(int target_index=0;target_index<4;target_index++) {
        int targets[]={1,3,5,500};int target=targets[target_index];
        for(int game=0;game<2;game++) {
            struct distributed_vip_state series={0};
            int round=0;
            series.game_number=game;series.escort_team=game;series.vip_slot=-1;
            while(series.phase!=VIP_FINISHED) {
                int reason=round<30?VIP_TIMEOUT:VIP_EXTRACTED;
                CHECK(vip_state_valid(&series,game,0,128,target));
                CHECK(vip_start_round(&series,round,0,1));
                CHECK(vip_end_round(&series,round,reason,target));
                CHECK(vip_state_valid(&series,game,0,128,target));
                if(round<30)CHECK(series.phase==VIP_INTERMISSION&&series.score[0]==0&&series.score[1]==0);
                if(series.phase==VIP_FINISHED)CHECK(series.score[series.escort_team]==target);
                else CHECK(vip_next_round(&series,round));
                CHECK(round<1100);round++;
            }
        }
    }
    /* Actual engine target, not only policy: a first-to-five game must
     * still run after the fifth attempt. */
    setup(0);variant.universal_variant.score_to_win=5;start_first();
    for(int attempt=0;attempt<9;attempt++) {
        int side=state.escort_team;
        if(side==0)units[state.vip_slot].object.position=flags[1].position;
        else engine.player_killed_player(player_ids[0],0,player_ids[state.vip_slot],0);
        if(side==0)advance(tick+1);
        if(attempt==8)CHECK(state.phase==VIP_FINISHED&&state.score[0]==5&&game_over==1);
        else {
            CHECK(state.phase==VIP_INTERMISSION&&!game_over);
            advance(tick+VIP_STAGE_TICKS);new_lives();advance(tick+1);advance(tick+VIP_STAGE_TICKS);
            CHECK(state.phase==VIP_ACTIVE);
        }
    }
    setup(0);variant.universal_variant.score_to_win=1;start_first();
    units[state.vip_slot].object.position=flags[1].position;advance(tick+1);
    CHECK(state.phase==VIP_FINISHED&&state.score[0]==1&&game_over==1);
    printf("PASS VIP native engine: %d checks\n",checks);
    return 0;
}
