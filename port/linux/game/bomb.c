/* Bomb Plant: host-authoritative single-site demolition on stock CTF bases. */
#include "cseries.h"
#include "game/game.h"
#include "game/game_engine.h"
#include "game/game_engine_playlist.h"
#include "game/players.h"
#include "game/players_runtime.h"
#include "memory/data.h"
#include "networking/network_game_globals.h"
#include "networking/network_game_manager.h"
#include "objects/objects.h"
#include "objects/object_types.h"
#include "scenario/scenario.h"
#include "scenario/scenario_definitions.h"
#include "text/unicode.h"
#include "units/units.h"
#include "units/unit_definitions.h"
#include "game_modes.h"
#include "bots.h"
#include "bomb.h"
#include "bomb_policy.h"
#include <string.h>

void platform_log(char const *format,...);
static struct game_engine engine,base;
static struct distributed_bomb_state state;
static real_point3d anchors[2];
static int map_checked,map_valid;
static long old_units[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static long action_tick[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static unsigned long action_held[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static long ready_since=NONE,last_update=NONE;
static real_point3d actor_origin;
boolean bomb_enabled(void){return game_modes_mode()==_game_mode_bomb;}
boolean bomb_staging(void){
    return bomb_enabled()&&(state.phase==BOMB_WAITING||state.phase==BOMB_INTERMISSION);
}
static uint32_t bomb_identity(long index)
{
    struct player_datum *p=player_try_and_get(index);
    struct network_player const *n;
    uint32_t hash=2166136261U;
    short i;
    if(!p) return 0;
    n=&p->network_player_data;
    for(i=0;i<NUMBEROF(n->name);i++) hash=(hash^(word)n->name[i])*16777619U;
    hash=(hash^(byte)n->machine_index)*16777619U;
    hash=(hash^(byte)n->controller_index)*16777619U;
    hash=(hash^(byte)n->player_list_index)*16777619U;
    return hash?hash:1;
}

static struct unit_datum *living(struct player_datum *p)
{
    struct unit_datum *u;
    if(!p||p->quit_out_of_game||p->unit_index==NONE) return NULL;
    u=unit_try_and_get(p->unit_index);
    return u&&!TEST_FLAG(u->object.damage_flags,_object_dead_bit)?u:NULL;
}

static boolean map_check(void)
{
    struct scenario *scenario;
    short side, i;
    boolean spawn[2]={FALSE,FALSE};
    if(map_checked) return map_valid;
    scenario=global_scenario_get();
    if(!scenario) return FALSE;
    map_checked=1;
    for(side=0;side<2;side++) {
        long index=find_netgame_flag(NULL,0.0f,0.0f,_netgame_flag_ctf_flag,side);
        struct scenario_netgame_flag *flag;
        if(index==NONE||index<0||index>=scenario->netgame_flags.count) return FALSE;
        flag=TAG_BLOCK_GET_ELEMENT(&scenario->netgame_flags,index,struct scenario_netgame_flag);
        anchors[side]=flag->position;
    }
    for(i=0;i<player_get_starting_location_count();i++) {
        struct player_starting_location const *location=player_get_starting_location(i);
        if(location && VALID_INDEX(location->team_index,2) &&
            match_game_type(game_engine_ctf,4,location->game_types)) spawn[location->team_index]=TRUE;
    }
    if(!spawn[0]||!spawn[1]) return FALSE;
    {
        real dx=anchors[0].x-anchors[1].x,dy=anchors[0].y-anchors[1].y,dz=anchors[0].z-anchors[1].z;
        real distance=dx*dx+dy*dy+dz*dz;
        /* Also rejects NaN and coincident anchors. */
        if(!(distance>36.0f && distance<100000000.0f)) return FALSE;
    }
    map_valid=1;
    return TRUE;
}

/* Round participants are bound to their original salted unit. A replacement
 * player or a late join waits for the next round rather than gaining a life. */
static long round_units[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static uint32_t round_identity[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static short round_team[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];

static struct unit_datum *participant(long index)
{
    long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(index);
    struct player_datum *p=player_try_and_get(index);
    if(!p||!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS)||
       p->unit_index!=round_units[slot]||bomb_identity(index)!=round_identity[slot]||
       p->team_index!=round_team[slot])return NULL;
    return living(p);
}
boolean bomb_out(long index)
{
    struct player_datum *p;
    if(!bomb_enabled()||state.phase==BOMB_WAITING)return FALSE;
    p=player_try_and_get(index);
    /* Living entrants remain alive on the scoreboard. Dead and late players
     * cannot spawn until WAITING, on the host or its clients. */
    return !living(p);
}
static boolean near(real_point3d const *a,real_point3d const *b,real radius)
{
    real x=a->x-b->x,y=a->y-b->y,z=a->z-b->z;
    return x*x+y*y<=radius*radius && z*z<=2.25f;
}
static long carrier(void)
{
    struct data_iterator it;
    struct player_datum *p;
    if(state.carrier_slot<0)return NONE;
    data_iterator_new(&it,player_data);
    while((p=(struct player_datum*)data_iterator_next(&it))!=NULL)
        if(DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index)==state.carrier_slot&&
           p->team_index==state.attack_team&&bomb_identity(it.datum_index)==state.carrier_identity&&
           participant(it.datum_index))return it.datum_index;
    return NONE;
}
/* 1 = planting, 2 = defusing. Pickups are automatic for living attackers. */
static int interaction(long index)
{
    struct player_datum *p=player_try_and_get(index);
    struct unit_datum *u=living(p);
    if(!p||!u||u->object.parent_object_index!=NONE||!map_check())return 0;
    if(!network_game_distributed_client()&&!participant(index))return 0;
    if(state.phase==BOMB_ACTIVE&&state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index)&&
       state.carrier_identity==bomb_identity(index)&&p->team_index==state.attack_team&&
       near(&u->object.position,&anchors[1-state.attack_team],2.0f))return 1;
    if(state.phase==BOMB_PLANTED&&p->team_index==1-state.attack_team&&
       near(&u->object.position,&anchors[1-state.attack_team],2.0f))return 2;
    return 0;
}
boolean bomb_player_action(long index,struct player_action const *action)
{
    long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(index);
    struct player_datum *p;
    boolean held;
    if(!bomb_enabled()||!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS))return FALSE;
    p=player_try_and_get(index);
    held=TEST_FLAG(action->control_flags,_unit_control_action_bit)!=0;
    if(p&&bots_machine_is_bot(p->network_player_data.machine_index))held=TRUE;
    else if(!(action->throttle.i*action->throttle.i+action->throttle.j*action->throttle.j<0.01f))held=FALSE;
    action_tick[slot]=game_time_get();
    action_held[slot]=held&&interaction(index);
    return action_held[slot]!=0;
}
static void clear_actor(void)
{
    state.actor_slot=-1;state.progress=0;
}
static void goals(void)
{
    real_point3d position;
    if((state.phase!=BOMB_ACTIVE&&state.phase!=BOMB_PLANTED)||!map_check()) {
        game_engine_clear_goal_position(0);game_engine_clear_goal_position(1);return;
    }
    position.x=state.position[0];position.y=state.position[1];position.z=state.position[2];
    game_engine_set_goal_position(0,&anchors[1-state.attack_team],0.5f,"default",NONE,NONE,NONE);
    /* Attackers track their carrier/drop; everyone sees a planted bomb. */
    game_engine_set_goal_position(1,&position,0.5f,"default",NONE,
        state.phase==BOMB_PLANTED?NONE:state.attack_team,NONE);
}
boolean bomb_bot_goal(long index,real_point3d *point)
{
    struct player_datum *p=player_try_and_get(index);
    if(!bomb_enabled()||!p||!map_check()||
       (state.phase!=BOMB_ACTIVE&&state.phase!=BOMB_PLANTED))return FALSE;
    if(state.phase==BOMB_ACTIVE&&p->team_index==state.attack_team&&state.carrier_slot==-1) {
        point->x=state.position[0];point->y=state.position[1];point->z=state.position[2];
    } else *point=anchors[1-state.attack_team];
    return TRUE;
}
static void abort_match(long now)
{
    state.phase=BOMB_FINISHED;state.phase_tick=now;state.reason=BOMB_ABORTED;
    state.carrier_slot=-1;state.carrier_identity=0;clear_actor();state.revision++;
    goals();game_engine_end_game();
}
static void finish_round(long now,int reason)
{
    if(!bomb_end_round(&state,(int)now,reason))return;
    goals();
    platform_log("bomb: round %ld result %d score %ld-%ld",(long)state.round_index+1,
        reason,(long)state.score[0],(long)state.score[1]);
    if(state.phase==BOMB_FINISHED)game_engine_end_game();
}
static void stage_reset(long now)
{
    struct data_iterator it;
    struct player_datum *p;
    struct object_iterator objects;
    csmemset(old_units,0xff,sizeof(old_units));
    csmemset(action_tick,0xff,sizeof(action_tick));
    csmemset(action_held,0,sizeof(action_held));
    object_iterator_new(&objects,_object_mask_projectile,0);
    while(object_iterator_next(&objects))object_delete(objects.index);
    data_iterator_new(&it,player_data);
    while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
        long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
        if(p->quit_out_of_game)continue;
        if(living(p)) {
            if(VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS))old_units[slot]=p->unit_index;
            unit_kill_no_statistics(p->unit_index);
        }
        p->respawn_timer=1;p->respawn_penalty=0;
    }
    state.round_index++;state.attack_team=(state.game_number&1)^(state.round_index&1);
    state.phase=BOMB_WAITING;state.phase_tick=now;state.reason=BOMB_NONE;
    ready_since=NONE;clear_actor();state.revision++;
}
static void update_interaction(long now)
{
    struct data_iterator it;
    struct player_datum *p;
    struct unit_datum *u;
    long actor=NONE,slot;
    int kind=0;
    data_iterator_new(&it,player_data);
    while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
        slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
        if(!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS)||!participant(it.datum_index)||
           !action_held[slot]||now-action_tick[slot]<0||now-action_tick[slot]>1)continue;
        kind=interaction(it.datum_index);
        if(!kind)continue;
        /* Keep the current defuser; a teammate cannot steal their progress. */
        if(actor==NONE||slot==state.actor_slot)actor=it.datum_index;
        if(slot==state.actor_slot)break;
    }
    if(actor==NONE){clear_actor();return;}
    slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(actor);u=participant(actor);
    if(state.actor_slot!=slot) {
        state.actor_slot=slot;state.progress=0;actor_origin=u->object.position;
    }
    if(!near(&u->object.position,&actor_origin,0.25f)){clear_actor();return;}
    state.progress++;
    if(state.progress>=(state.phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS)) {
        if(state.phase==BOMB_PLANTED)finish_round(now,BOMB_DEFUSED);
        else {
            state.phase=BOMB_PLANTED;state.phase_tick=now;
            state.position[0]=anchors[1-state.attack_team].x;
            state.position[1]=anchors[1-state.attack_team].y;
            state.position[2]=anchors[1-state.attack_team].z;
            state.carrier_slot=-1;state.carrier_identity=0;clear_actor();
            platform_log("bomb: planted in round %ld",(long)state.round_index+1);
        }
    }
}
static void update(void)
{
    long now,candidate=NONE,bot=NONE,owner;
    int count[2]={0,0},alive[2]={0,0},ready=1,reason;
    struct data_iterator it;
    struct player_datum *p;
    struct unit_datum *u;
    if(!game_engine_in_play())return;
    goals();
    if(network_game_distributed_client()||state.phase==BOMB_FINISHED)return;
    now=game_time_get();
    if(now<0||now==last_update)return;
    last_update=now;
    if(!map_check()){abort_match(now);return;}
    if(state.phase==BOMB_INTERMISSION) {
        if(now-state.phase_tick>=BOMB_STAGE_TICKS)stage_reset(now);
        return;
    }
    data_iterator_new(&it,player_data);
    while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
        long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
        if(p->quit_out_of_game||!VALID_INDEX(p->team_index,2))continue;
        count[p->team_index]++;u=living(p);
        if(participant(it.datum_index))alive[p->team_index]++;
        if(!u||!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS)||old_units[slot]==p->unit_index){ready=0;continue;}
        if(p->team_index==state.attack_team) {
            if(bots_machine_is_bot(p->network_player_data.machine_index)) {
                if(bot==NONE)bot=it.datum_index;
            } else if(candidate==NONE)candidate=it.datum_index;
        }
    }
    if(state.phase==BOMB_WAITING) {
        if(now-state.phase_tick>=BOMB_WAIT_TICKS){abort_match(now);return;}
        if(!ready||!count[0]||!count[1]){ready_since=NONE;return;}
        if(ready_since==NONE)ready_since=now;
        if(now-ready_since<BOMB_STAGE_TICKS)return;
        if(candidate==NONE)candidate=bot;
        if(candidate==NONE)return;
        csmemset(round_identity,0,sizeof(round_identity));
        data_iterator_new(&it,player_data);
        while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
            long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
            if(!p->quit_out_of_game&&living(p)&&VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS)&&VALID_INDEX(p->team_index,2)) {
                round_units[slot]=p->unit_index;round_identity[slot]=bomb_identity(it.datum_index);round_team[slot]=p->team_index;
            }
        }
        state.phase=BOMB_ACTIVE;state.phase_tick=now;
        state.carrier_slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(candidate);state.carrier_identity=bomb_identity(candidate);
        u=participant(candidate);
        state.position[0]=u->object.position.x;state.position[1]=u->object.position.y;state.position[2]=u->object.position.z;
    } else {
        /* Resolve fuse/deaths/round timeout before accepting a last-tick action.
         * Once planted, attacker elimination deliberately has no effect. */
        reason=bomb_outcome(state.phase==BOMB_PLANTED,alive[state.attack_team],alive[1-state.attack_team],
            (int)(now-state.phase_tick),FALSE);
        if(reason!=BOMB_NONE){finish_round(now,reason);return;}
        if(state.phase==BOMB_ACTIVE) {
            owner=carrier();
            if(owner==NONE){state.carrier_slot=-1;state.carrier_identity=0;}
            if(state.carrier_slot==-1) {
                data_iterator_new(&it,player_data);
                while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
                    real_point3d pos;
                    u=participant(it.datum_index);
                    pos.x=state.position[0];pos.y=state.position[1];pos.z=state.position[2];
                    if(p->team_index==state.attack_team&&u&&u->object.parent_object_index==NONE&&near(&u->object.position,&pos,1.5f)) {
                        state.carrier_slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
                        state.carrier_identity=bomb_identity(it.datum_index);owner=it.datum_index;break;
                    }
                }
            }
            if(owner!=NONE) {
                u=participant(owner);
                state.position[0]=u->object.position.x;state.position[1]=u->object.position.y;state.position[2]=u->object.position.z;
            }
        }
        update_interaction(now);
    }
    /* The complete state can change every simulation tick (carrier position,
     * progress); every distinct snapshot receives a fresh revision. */
    state.revision++;goals();
}
static long score(long index,enum get_score_type type)
{
    struct player_datum *p=player_try_and_get(index);
    (void)type;
    return p&&VALID_INDEX(p->team_index,2)?state.score[p->team_index]:0;
}
static wchar_t *score_text(long index,wchar_t *out)
{
    usprintf(out,L"%ld",score(index,_get_score_individual));return out;
}
static wchar_t *team_text(long team,wchar_t *out)
{
    usprintf(out,L"%ld",VALID_INDEX(team,2)?(long)state.score[team]:0L);return out;
}
static wchar_t *score_name(wchar_t *out)
{
    ustrncpy(out,L"ROUNDS",7);return out;
}
static long winner(long index)
{
    struct player_datum *p=player_try_and_get(index);
    if(!p||!VALID_INDEX(p->team_index,2)||state.phase!=BOMB_FINISHED||state.reason==BOMB_ABORTED)return NONE;
    return state.score[p->team_index]>state.score[1-p->team_index];
}
static boolean init(void)
{
    struct game_variant *v=game_engine_get_variant();
    csmemset(&state,0,sizeof(state));
    state.game_number=network_game_get_game()?network_game_get_number_of_games_played():0;
    state.attack_team=state.game_number&1;state.carrier_slot=-1;state.actor_slot=-1;
    map_checked=map_valid=0;ready_since=last_update=NONE;
    csmemset(old_units,0xff,sizeof(old_units));csmemset(round_units,0xff,sizeof(round_units));
    csmemset(round_identity,0,sizeof(round_identity));csmemset(round_team,0xff,sizeof(round_team));
    csmemset(action_tick,0xff,sizeof(action_tick));csmemset(action_held,0,sizeof(action_held));
    v->universal_variant.lives=0;v->universal_variant.odd_man_out=FALSE;
    v->game_engine_variant.slayer.kill_in_order=FALSE;
    return base.initialize_for_new_map?base.initialize_for_new_map():TRUE;
}
struct game_engine *bomb_engine_get(struct game_engine const *slayer)
{
    base=*slayer;engine=*slayer;
    engine.initialize_for_new_map=init;engine.update=update;
    /* Kills still reach career/medals, but round victory belongs to update. */
    engine.player_killed_player=NULL;
    engine.get_player_score=score;engine.format_player_score=score_text;
    engine.format_team_name=team_text;engine.format_score_name=score_name;
    engine.format_message=NULL;engine.did_player_win=winner;
    return &engine;
}
void bomb_format_title(long index,wchar_t *title)
{
    struct player_datum *p=player_try_and_get(index);
    long ticks=MAX(0,(state.phase==BOMB_PLANTED?BOMB_FUSE_TICKS:BOMB_ROUND_TICKS)-(game_time_get()-state.phase_tick));
    wchar_t const *task=state.phase==BOMB_PLANTED?L"DEFEND BOMB":L"PLANT AT SITE";
    if(p&&p->team_index!=state.attack_team)task=state.phase==BOMB_PLANTED?L"HOLD ACTION TO DEFUSE":L"DEFEND SITE";
    else if(state.phase==BOMB_ACTIVE&&state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index))task=L"CARRYING BOMB: HOLD ACTION";
    if(state.phase==BOMB_FINISHED)
        usnprintf(title,80,state.reason==BOMB_ABORTED?L"Bomb Run unavailable: needs two teams and CTF bases":L"Bomb Run finished | Red %d - Blue %d",state.score[0],state.score[1]);
    else if(state.phase==BOMB_WAITING)
        usnprintf(title,80,L"Bomb Run %d/%d | Preparing teams",state.round_index+1,BOMB_ROUNDS);
    else if(state.phase==BOMB_INTERMISSION)
        usnprintf(title,80,L"Round complete | Red %d - Blue %d | Switching",state.score[0],state.score[1]);
    else if(state.actor_slot>=0)
        usnprintf(title,80,L"%s %d%% | %ld:%02ld | R%d B%d",state.phase==BOMB_PLANTED?L"DEFUSING":L"PLANTING",
            state.progress*100/(state.phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS),
            ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    else usnprintf(title,80,L"%s | %ld:%02ld | R%d B%d",task,ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    title[79]=0;
}
long bomb_write_network_state(byte *buffer,long size)
{
    if(size<(long)sizeof(state))return 0;
    csmemcpy(buffer,&state,sizeof(state));return sizeof(state);
}
boolean bomb_read_network_state(byte const *buffer,long size,boolean first)
{
    struct distributed_bomb_state next;
    if(!network_game_distributed_client()||size!=(long)sizeof(next))return FALSE;
    csmemcpy(&next,buffer,sizeof(next));
    if(!bomb_state_valid(&next,network_game_get_number_of_games_played(),first?0:state.revision,
        HALO_PORT_MAXIMUM_NETWORK_PLAYERS))return FALSE;
    if(!first&&next.revision==state.revision&&memcmp(&next,&state,sizeof(next)))return FALSE;
    state=next;goals();return TRUE;
}
