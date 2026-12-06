/* Bomb Plant: host-authoritative two-site demolition using authored map locations. */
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
#include "objects/object_definitions.h"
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
/* The host owns one skull. Ordinary inventory/object replication carries it
 * to clients, including its third slot; no second set of cosmetic objects. */
static long bomb_object=NONE,bomb_unit=NONE;
void unit_network_add_weapon(long unit_index,long weapon_index,short slot);
void unit_network_forget_weapon(long unit_index,short slot);
static real_point3d anchors[2],map_sites[2][2];
static int attack_site;
static int announced_start=-1,announced_plant=-1,announced_result=-1;
#ifdef HALO_ANDROID
extern int host_android_announce_bomb(int event);
#endif
static void announce(int event)
{
#ifdef HALO_ANDROID
    (void)host_android_announce_bomb(event);
#else
    (void)event;
#endif
}
static void present(void)
{
    if(state.phase==BOMB_ACTIVE && announced_start!=state.round_index) {
        announced_start=state.round_index;announce(3+state.round_index%3);
    }
    if(state.phase==BOMB_PLANTED && announced_plant!=state.round_index) {
        announced_plant=state.round_index;announce(0);
    }
    if((state.phase==BOMB_INTERMISSION || state.phase==BOMB_FINISHED) &&
       state.reason>=BOMB_EXPLODED && state.reason<=BOMB_TIMEOUT &&
       announced_result!=state.round_index) {
        announced_result=state.round_index;
        announce(state.reason==BOMB_DEFUSED?6:
            state.reason==BOMB_EXPLODED || state.reason==BOMB_DEFENDERS_DEAD?1:2);
    }
}
static real_point3d site_point(int site)
{
    real_point3d point;
    point.x=state.sites[site][0];point.y=state.sites[site][1];point.z=state.sites[site][2];
    return point;
}
static void round_sites(void)
{
    int i,j;
    for(i=0;i<2;i++)for(j=0;j<3;j++)state.sites[i][j]=map_sites[1-state.attack_team][i].n[j];
    state.site_count=2;state.planted_site=-1;
}
/* Site B must be separated from A, on the defending half of the map and
 * reachable on foot from both bases. Prefer lateral separation over moving
 * the objective straight toward the attackers' spawn. */
static void site_candidate(int side,real_point3d const *candidate,real *best)
{
    real_point3d ground,other;
    real ax=candidate->x-anchors[side].x,ay=candidate->y-anchors[side].y;
    real bx=candidate->x-anchors[1-side].x,by=candidate->y-anchors[1-side].y;
    real dx=anchors[side].x-anchors[1-side].x,dy=anchors[side].y-anchors[1-side].y;
    real separation=ax*ax+ay*ay,span=dx*dx+dy*dy;
    real lateral=ax*dy-ay*dx,score;
    if(!(candidate->z>=-100000.0f && candidate->z<=100000.0f))return;
    if(!(separation>=36.0f && separation<=span*0.5625f && separation<(bx*bx+by*by)*0.8f))return;
    score=separation+lateral*lateral/span;
    if(score<=*best || !bots_objective_route(&anchors[side],candidate,&ground) ||
       !bots_objective_route(&anchors[1-side],&ground,&other))return;
    ax=ground.x-anchors[side].x;ay=ground.y-anchors[side].y;
    if(ax*ax+ay*ay<36.0f)return;
    *best=score;map_sites[side][1]=ground;
}
static int map_checked,map_valid;
static long old_units[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static long action_tick[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static long action_unit[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static unsigned long action_held[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static char const *action_blocked[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static char const *action_logged[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static char const *actor_blocked(long index,long now);
static long ready_since=NONE,last_update=NONE;
static real_point3d actor_origin;
static real_point3d patrol_points[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static long patrol_units[HALO_PORT_MAXIMUM_NETWORK_PLAYERS],patrol_until[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static boolean patrol_valid[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
static int patrol_rotation;
boolean bomb_enabled(void){return game_modes_mode()==_game_mode_bomb;}
boolean bomb_weapon_is_bomb(long index)
{
    struct object_datum *object;
    if(!bomb_enabled() || index==NONE)return FALSE;
    object=object_try_and_get_and_verify_type(index,_object_mask_weapon);
    return object && object->definition_index==get_ball_definition_index();
}
boolean bomb_can_delete_skull(long index)
{
    struct object_header_datum *header;
    if(!bomb_weapon_is_bomb(index))return FALSE;
    /* object_delete marks the header now; weapon_delete runs later, after
     * remove_bomb has cleared/replaced the active handle. Only an owned
     * skull can enter that deletion path; its marked header completes it. */
    header=object_header_get(index);
    return index==bomb_object || TEST_FLAG(header->flags,_object_header_being_deleted_bit);
}
static void remove_bomb(void)
{
    struct unit_datum *u=unit_try_and_get(bomb_unit);
    short slot;
    if(u)for(slot=0;slot<MAXIMUM_WEAPONS_PER_UNIT;slot++)
        if(u->unit.weapon_object_indices[slot]==bomb_object && bomb_object!=NONE)
            unit_network_forget_weapon(bomb_unit,slot);
    if(bomb_weapon_is_bomb(bomb_object))object_delete(bomb_object);
    bomb_object=bomb_unit=NONE;
}
static boolean allow_pick_up(long unit_index,long weapon_index)
{
    struct unit_datum *u;
    short slot;
    if(!bomb_weapon_is_bomb(weapon_index))
        return base.allow_pick_up?base.allow_pick_up(unit_index,weapon_index):TRUE;
    /* Ownership is assigned by the host's living-attacker pickup rule.
     * Ready checks may keep an already assigned skull in the inventory. */
    u=unit_try_and_get(unit_index);
    if(u)for(slot=0;slot<MAXIMUM_WEAPONS_PER_UNIT;slot++)
        if(u->unit.weapon_object_indices[slot]==weapon_index)return TRUE;
    return FALSE;
}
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
    if(network_game_distributed_client())return state.site_count==2;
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
    for(side=0;side<2;side++) {
        real best=-1.0f;
        map_sites[side][0]=anchors[side];
        for(i=0;i<player_get_starting_location_count();i++) {
            struct player_starting_location const *location=player_get_starting_location(i);
            if(location && match_game_type(game_engine_ctf,4,location->game_types))
                site_candidate(side,&location->position,&best);
        }
        for(i=0;i<scenario->netgame_equipment.count;i++) {
            struct scenario_netgame_equipment *equipment=TAG_BLOCK_GET_ELEMENT(
                &scenario->netgame_equipment,i,struct scenario_netgame_equipment);
            site_candidate(side,&equipment->position,&best);
        }
        if(best<0) {
            platform_log("bomb: no separated walkable B site for team %d",side);
            return FALSE;
        }
    }
    round_sites();state.revision++;
    platform_log("bomb: A/B sites validated for both defending teams");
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
static short bomb_slot(struct unit_datum *u)
{
    short slot;
    if(u)for(slot=0;slot<MAXIMUM_WEAPONS_PER_UNIT;slot++)
        if(bomb_weapon_is_bomb(u->unit.weapon_object_indices[slot]))return slot;
    return NONE;
}
static boolean sync_bomb(void)
{
    long owner=state.phase==BOMB_ACTIVE?carrier():NONE;
    struct player_datum *p=player_try_and_get(owner);
    long desired=p?p->unit_index:NONE;
    struct unit_datum *u=unit_try_and_get(desired);
    struct object_placement_data placement;
    if(network_game_distributed_client())return TRUE;
    if(state.phase!=BOMB_ACTIVE && state.phase!=BOMB_PLANTED) {
        remove_bomb();return TRUE;
    }
    if(bomb_weapon_is_bomb(bomb_object) && desired==bomb_unit &&
        (!u || bomb_slot(u)!=NONE))return TRUE;
    remove_bomb();
    if(get_ball_definition_index()==NONE || (u && u->unit.weapon_object_indices[2]!=NONE)) {
        platform_log("bomb: cannot provide physical skull (tag %ld, third slot occupied %d)",
            get_ball_definition_index(),u && u->unit.weapon_object_indices[2]!=NONE);
        return FALSE;
    }
    object_placement_data_new(&placement,get_ball_definition_index(),NONE);
    placement.position.x=state.position[0];placement.position.y=state.position[1];
    placement.position.z=state.position[2]+0.15f;
    placement.owner_team_index=state.attack_team;
    bomb_object=object_new(&placement);
    if(bomb_object==NONE){platform_log("bomb: physical skull creation failed");return FALSE;}
    if(u) {
        /* Halo already has four inventory entries; reserve entry 2 for
         * the bomb without replacing either of the two normal weapons. */
        unit_network_add_weapon(desired,bomb_object,2);bomb_unit=desired;
        platform_log("bomb: skull equipped to carrier unit %ld in third slot",desired);
    }
    return TRUE;
}
static int site_at(real_point3d const *position)
{
    int i;
    for(i=0;i<state.site_count;i++) {
        real_point3d point=site_point(i);
        if(near(position,&point,2.0f))return i;
    }
    return -1;
}
/* One bot recovers or defuses; the rest cover. Stable slot tie-breaks keep
 * them from swapping roles every tick. A human holding Action keeps priority. */
static long nearest_bot(int team,real_point3d const *point)
{
    struct data_iterator it;
    struct player_datum *p;
    struct unit_datum *u;
    long chosen=NONE;
    real best=REAL_MAX;
    data_iterator_new(&it,player_data);
    while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
        real x,y,z,distance;
        if(p->team_index!=team || !bots_machine_is_bot(p->network_player_data.machine_index))continue;
        u=participant(it.datum_index);
        if(!u || u->object.parent_object_index!=NONE)continue;
        if(DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index)==state.actor_slot)return it.datum_index;
        x=u->object.position.x-point->x;y=u->object.position.y-point->y;z=u->object.position.z-point->z;
        distance=x*x+y*y+z*z;
        if(distance<best) {best=distance;chosen=it.datum_index;}
    }
    return chosen;
}
/* 1 = planting, 2 = defusing. Pickups are automatic for living attackers. */
static int interaction(long index)
{
    struct player_datum *p=player_try_and_get(index);
    struct unit_datum *u=living(p);
    real_point3d point;
    if(!p||!u||u->object.parent_object_index!=NONE||!map_check())return 0;
    if(!network_game_distributed_client()&&!participant(index))return 0;
    if(state.phase==BOMB_ACTIVE&&state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index)&&
       state.carrier_identity==bomb_identity(index)&&p->team_index==state.attack_team&&
       bomb_slot(u)!=NONE && u->unit.current_weapon_index==bomb_slot(u)&&
       site_at(&u->object.position)>=0)return 1;
    if(state.phase!=BOMB_PLANTED || p->team_index!=1-state.attack_team)return 0;
    point=site_point(state.planted_site);
    if(!near(&u->object.position,&point,2.0f))return 0;
    if(bots_machine_is_bot(p->network_player_data.machine_index) &&
       nearest_bot(1-state.attack_team,&point)!=index)return 0;
    return 2;
}
boolean bomb_player_action(long index,struct player_action *action)
{
    long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(index);
    struct player_datum *p;
    struct unit_datum *u;
    short slot_bomb;
    boolean held;
    if(!bomb_enabled()||!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS))return FALSE;
    p=player_try_and_get(index);
    u=living(p);slot_bomb=bomb_slot(u);
    held=TEST_FLAG(action->control_flags,_unit_control_action_bit)!=0;
    /* Holding X at a site readies the carrier's skull automatically.
     * A gun's current slot must not silently block a five-second plant. */
    if(p && u && slot_bomb!=NONE &&
       (held||bots_machine_is_bot(p->network_player_data.machine_index)) &&
       state.phase==BOMB_ACTIVE && state.carrier_slot==slot &&
       state.carrier_identity==bomb_identity(index) && p->team_index==state.attack_team &&
       site_at(&u->object.position)>=0 &&
       (action->desired_weapon_index==NONE ||
        action->desired_weapon_index==u->unit.current_weapon_index || action->desired_weapon_index==slot_bomb))
    {
        action->desired_weapon_index=slot_bomb;
        player_control_set_desired_weapon(p->unit_index,slot_bomb);
    }
    if(p&&bots_machine_is_bot(p->network_player_data.machine_index))held=TRUE;
    action_blocked[slot]=held?NULL:"released";
    if(!(action->throttle.i*action->throttle.i+action->throttle.j*action->throttle.j<0.01f)) {
        held=FALSE;action_blocked[slot]="movement-input";
    }
    /* NONE means retain the desired weapon (unit_control), not holster it.
     * Bots normally send NONE; explicit requests for a gun still cancel. */
    if(state.phase==BOMB_ACTIVE && action->desired_weapon_index!=NONE &&
       action->desired_weapon_index!=slot_bomb) {
        held=FALSE;action_blocked[slot]="weapon-request";
    }
    action_tick[slot]=game_time_get();
    action_unit[slot]=p?p->unit_index:NONE;
    action_held[slot]=held&&interaction(index);
    if(p && u && state.phase==BOMB_ACTIVE && state.carrier_slot==slot &&
       site_at(&u->object.position)>=0) {
        char const *reason=action_held[slot]?"eligible":actor_blocked(index,game_time_get());
        if(!action_logged[slot] || strcmp(action_logged[slot],reason)) {
            platform_log("bomb: slot %ld input %s tick %ld current=%d desired=%d request=%d held=%d",
                slot,reason,game_time_get(),u->unit.current_weapon_index,u->unit.desired_weapon_index,
                action->desired_weapon_index,held);
            action_logged[slot]=reason;
        }
    }
    if(u && slot_bomb!=NONE && u->unit.current_weapon_index==slot_bomb) {
        /* A selected bomb cannot fire, throw grenades or be swapped for
         * a ground weapon by the same X hold that is meant to plant it. */
        action->control_flags&=~(UNIT_CONTROL_GUNNER_MASK|FLAG(_unit_control_use_equipment_bit)|
            FLAG(_unit_control_swap_weapons_bit)|FLAG(_unit_control_action_bit));
        action->primary_trigger=0;
    }
    return action_held[slot]!=0;
}
static void clear_actor(void)
{
    state.actor_slot=-1;state.progress=0;
}
static void cancel_actor(long now,char const *reason)
{
    if(state.actor_slot>=0) {
        struct unit_datum *u=unit_try_and_get(action_unit[state.actor_slot]);
        platform_log("bomb: slot %d cancelled %s at %d/150 tick %ld reason=%s input-age=%ld current=%d desired=%d",
            state.actor_slot,state.phase==BOMB_PLANTED?"defusing":"planting",state.progress,now,reason,
            now-action_tick[state.actor_slot],u?u->unit.current_weapon_index:NONE,
            u?u->unit.desired_weapon_index:NONE);
    }
    clear_actor();
}
static char const *actor_blocked(long index,long now)
{
    long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(index);
    struct player_datum *p=player_try_and_get(index);
    struct unit_datum *u=living(p);
    if(!p||p->quit_out_of_game)return "disconnected";
    if(!u)return "dead";
    if(!participant(index))return "participant-changed";
    if(action_unit[slot]!=p->unit_index)return "input-unit-changed";
    if(now-action_tick[slot]<0||now-action_tick[slot]>1)return "stale-input";
    if(action_blocked[slot])return action_blocked[slot];
    if(u->object.parent_object_index!=NONE)return "in-vehicle";
    if(state.phase==BOMB_ACTIVE) {
        if(state.carrier_slot!=slot||state.carrier_identity!=bomb_identity(index))return "carrier-changed";
        if(bomb_slot(u)==NONE)return "skull-missing";
        if(u->unit.current_weapon_index!=bomb_slot(u))return "skull-not-selected";
        if(site_at(&u->object.position)<0)return "left-site";
    } else if(state.phase==BOMB_PLANTED) {
        real_point3d point=site_point(state.planted_site);
        if(!near(&u->object.position,&point,2.0f))return "left-site";
    }
    return "ineligible";
}
static void goals(void)
{
    real_point3d position,site;
    int i;
    present();
    if((state.phase!=BOMB_ACTIVE&&state.phase!=BOMB_PLANTED)||!map_check()) {
        for(i=0;i<3;i++)game_engine_clear_goal_position((short)i);
        return;
    }
    for(i=0;i<2;i++) {
        site=site_point(i);
        game_engine_set_goal_position((short)i,&site,0.5f,"default",NONE,NONE,NONE);
    }
    position.x=state.position[0];position.y=state.position[1];position.z=state.position[2];
    game_engine_set_goal_position(2,&position,0.5f,"default",NONE,
        state.phase==BOMB_PLANTED?NONE:state.attack_team,NONE);
}
boolean bomb_bot_committed(long index)
{
    struct player_datum *p=player_try_and_get(index);
    real_point3d point;
    if(!bomb_enabled()||!p||!participant(index))return FALSE;
    if(state.phase==BOMB_ACTIVE && p->team_index==state.attack_team) {
        if(state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index))return TRUE;
        point.x=state.position[0];point.y=state.position[1];point.z=state.position[2];
        return state.carrier_slot==-1 && nearest_bot(state.attack_team,&point)==index;
    }
    if(state.phase!=BOMB_PLANTED || p->team_index!=1-state.attack_team)return FALSE;
    point=site_point(state.planted_site);
    return nearest_bot(1-state.attack_team,&point)==index;
}
static boolean patrol_goal(long index,long rank,real_point3d *point)
{
    long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(index),now=game_time_get();
    struct player_datum *p=player_try_and_get(index);
    struct unit_datum *u=participant(index);
    real_point3d old;
    boolean had;
    long seed;
    if(!u||!VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS))return FALSE;
    if(patrol_units[slot]!=p->unit_index || now>=patrol_until[slot] ||
        (patrol_valid[slot]&&near(&u->object.position,&patrol_points[slot],1.5f))) {
        had=patrol_valid[slot]&&patrol_units[slot]==p->unit_index;
        old=patrol_points[slot];
        seed=local_random_range(0,32767)+rank*17;
        patrol_units[slot]=p->unit_index;
        patrol_valid[slot]=bots_objective_patrol(&anchors[p->team_index],
            &map_sites[p->team_index][1],&anchors[1-p->team_index],
            &u->object.position,had?&old:NULL,seed,&patrol_points[slot]);
        patrol_until[slot]=now+(patrol_valid[slot]?6+seed%5:3)*30;
        if(patrol_valid[slot])platform_log("bomb: patrol slot %ld target %.2f %.2f %.2f",slot,
            (double)patrol_points[slot].x,(double)patrol_points[slot].y,(double)patrol_points[slot].z);
    }
    if(!patrol_valid[slot])return FALSE;
    *point=patrol_points[slot];return TRUE;
}
boolean bomb_bot_goal(long index,real_point3d *point)
{
    struct player_datum *p=player_try_and_get(index);
    real_point3d center;
    struct unit_datum *owner;
    long ordinal=0,bot_ordinal=NONE,bots=0,patrols,rank;
    boolean before=TRUE;
    struct data_iterator it;
    struct player_datum *other;
    if(!bomb_enabled()||!p||!participant(index)||!map_check()||
       (state.phase!=BOMB_ACTIVE&&state.phase!=BOMB_PLANTED))return FALSE;
    data_iterator_new(&it,player_data);
    while((other=(struct player_datum*)data_iterator_next(&it))!=NULL) {
        if(other->team_index!=p->team_index || !participant(it.datum_index))continue;
        if(it.datum_index==index) {
            if(bots_machine_is_bot(p->network_player_data.machine_index))bot_ordinal=bots;
            before=FALSE;
        } else if(before)ordinal++;
        if(bots_machine_is_bot(other->network_player_data.machine_index))bots++;
    }
    if(state.phase==BOMB_PLANTED)center=site_point(state.planted_site);
    else if(p->team_index!=state.attack_team) {
        patrols=bomb_patrol_count((int)bots);
        rank=bot_ordinal==NONE||bots<=0?NONE:(bot_ordinal+patrol_rotation)%bots;
        if(rank>=0 && rank<patrols &&
            patrol_goal(index,rank,point))return TRUE;
        /* Excluding the patrol ranks leaves an alternating guard at A/B. */
        center=site_point((int)(rank>=patrols?(rank-patrols)%2:ordinal%2));
    }
    else if(state.carrier_slot==-1) {
        if(bomb_bot_committed(index)) {
            center.x=state.position[0];center.y=state.position[1];center.z=state.position[2];
        } else center=site_point((int)(ordinal%2));
    } else if(state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index))center=site_point(attack_site);
    else {
        owner=participant(carrier());
        center=owner?owner->object.position:site_point(attack_site);
    }
    *point=center;
    if(!bomb_bot_committed(index))bots_objective_cover(&center,ordinal,point);
    return TRUE;
}
static void abort_match(long now)
{
    state.phase=BOMB_FINISHED;state.phase_tick=now;state.reason=BOMB_ABORTED;
    state.carrier_slot=-1;state.carrier_identity=0;clear_actor();state.revision++;
    remove_bomb();
    goals();game_engine_end_game();
}
static void finish_round(long now,int reason)
{
    if(!bomb_end_round(&state,(int)now,reason))return;
    remove_bomb();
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
    csmemset(action_unit,0xff,sizeof(action_unit));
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
    round_sites();ready_since=NONE;clear_actor();state.revision++;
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
           action_unit[slot]!=p->unit_index||
           !action_held[slot]||now-action_tick[slot]<0||now-action_tick[slot]>1)continue;
        kind=interaction(it.datum_index);
        if(!kind)continue;
        /* Keep the current defuser; a teammate cannot steal their progress. */
        if(actor==NONE||slot==state.actor_slot)actor=it.datum_index;
        if(slot==state.actor_slot)break;
    }
    if(actor==NONE) {
        /* Find the salted player identity for the previous actor's slot. */
        if(state.actor_slot>=0) {
            data_iterator_new(&it,player_data);
            while((p=(struct player_datum*)data_iterator_next(&it))!=NULL)
                if(DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index)==state.actor_slot)break;
            cancel_actor(now,p?actor_blocked(it.datum_index,now):"player-removed");
        }
        return;
    }
    slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(actor);u=participant(actor);kind=interaction(actor);
    if(state.actor_slot!=slot) {
        state.actor_slot=slot;state.progress=0;actor_origin=u->object.position;
        platform_log("bomb: slot %ld began %s (five seconds) tick %ld",slot,kind==1?"planting":"defusing",now);
    }
    if(!near(&u->object.position,&actor_origin,0.25f)){cancel_actor(now,"moved-from-origin");return;}
    state.progress++;
    if(state.progress%30==0)platform_log("bomb: slot %ld %s progress %d/150 tick %ld",slot,
        kind==1?"planting":"defusing",state.progress,now);
    if(state.progress>=(state.phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS)) {
        if(state.phase==BOMB_PLANTED)finish_round(now,BOMB_DEFUSED);
        else {
            int site=site_at(&u->object.position);
            real_point3d point;
            if(site<0){clear_actor();return;}
            point=site_point(site);
            state.phase=BOMB_PLANTED;state.phase_tick=now;state.planted_site=site;
            state.position[0]=point.x;state.position[1]=point.y;state.position[2]=point.z;
            state.carrier_slot=-1;state.carrier_identity=0;clear_actor();
            platform_log("bomb: planted at site %c in round %ld",'A'+site,(long)state.round_index+1);
        }
    }
}
static void update(void)
{
    long now,candidate,owner,attackers[HALO_PORT_MAXIMUM_NETWORK_PLAYERS];
    short attacker_count=0;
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
        if(state.phase==BOMB_WAITING && p->team_index==state.attack_team)
            attackers[attacker_count++]=it.datum_index;
    }
    if(state.phase==BOMB_WAITING) {
        if(now-state.phase_tick>=BOMB_WAIT_TICKS){abort_match(now);return;}
        if(!ready||!count[0]||!count[1]){ready_since=NONE;return;}
        if(ready_since==NONE)ready_since=now;
        if(now-ready_since<BOMB_STAGE_TICKS)return;
        if(!attacker_count)return;
        /* One host draw when staging completes: humans and bots share
         * the same pool, with no preference for the host or first human. */
        candidate=attackers[local_random_range(0,attacker_count)];
        platform_log("bomb: opening carrier slot %ld (%s), chosen from %d attackers",
            (long)DATUM_INDEX_TO_ABSOLUTE_INDEX(candidate),
            bots_machine_is_bot(player_try_and_get(candidate)->network_player_data.machine_index)?"bot":"player",
            attacker_count);
        csmemset(round_identity,0,sizeof(round_identity));
        data_iterator_new(&it,player_data);
        while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
            long slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
            if(!p->quit_out_of_game&&living(p)&&VALID_INDEX(slot,HALO_PORT_MAXIMUM_NETWORK_PLAYERS)&&VALID_INDEX(p->team_index,2)) {
                round_units[slot]=p->unit_index;round_identity[slot]=bomb_identity(it.datum_index);round_team[slot]=p->team_index;
            }
        }
        attack_site=local_random_range(0,2);
        patrol_rotation=local_random_range(0,32767);
        csmemset(patrol_units,0xff,sizeof(patrol_units));
        csmemset(patrol_valid,0,sizeof(patrol_valid));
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
            if(owner==NONE){
                if(state.carrier_slot!=-1) {
                    u=unit_try_and_get(round_units[state.carrier_slot]);
                    if(u) {
                        state.position[0]=u->object.position.x;state.position[1]=u->object.position.y;
                        state.position[2]=u->object.position.z;
                    }
                    cancel_actor(now,"carrier-lost");csmemset(action_held,0,sizeof(action_held));
                }
                if(state.carrier_slot!=-1)platform_log("bomb: carrier lost, dropped at %.2f %.2f %.2f",
                    state.position[0],state.position[1],state.position[2]);
                state.carrier_slot=-1;state.carrier_identity=0;
            }
            if(state.carrier_slot==-1) {
                data_iterator_new(&it,player_data);
                while((p=(struct player_datum*)data_iterator_next(&it))!=NULL) {
                    real_point3d pos;
                    u=participant(it.datum_index);
                    pos.x=state.position[0];pos.y=state.position[1];pos.z=state.position[2];
                    if(p->team_index==state.attack_team&&u&&u->object.parent_object_index==NONE&&near(&u->object.position,&pos,1.5f)) {
                        state.carrier_slot=DATUM_INDEX_TO_ABSOLUTE_INDEX(it.datum_index);
                        state.carrier_identity=bomb_identity(it.datum_index);owner=it.datum_index;
                        clear_actor();csmemset(action_held,0,sizeof(action_held));
                        platform_log("bomb: recovered by slot %ld",(long)state.carrier_slot);break;
                    }
                }
            }
            if(owner!=NONE) {
                u=participant(owner);
                state.position[0]=u->object.position.x;state.position[1]=u->object.position.y;state.position[2]=u->object.position.z;
            }
        }
        if(!sync_bomb()){abort_match(now);return;}
        update_interaction(now);
    }
    /* The complete state can change every simulation tick (carrier position,
     * progress); every distinct snapshot receives a fresh revision. */
    if(!sync_bomb()){abort_match(now);return;}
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
    state.attack_team=state.game_number&1;state.carrier_slot=-1;state.actor_slot=-1;state.planted_site=-1;
    map_checked=map_valid=0;ready_since=last_update=NONE;
    announced_start=announced_plant=announced_result=-1;
    bomb_object=bomb_unit=NONE;
    csmemset(old_units,0xff,sizeof(old_units));csmemset(round_units,0xff,sizeof(round_units));
    csmemset(round_identity,0,sizeof(round_identity));csmemset(round_team,0xff,sizeof(round_team));
    csmemset(action_tick,0xff,sizeof(action_tick));csmemset(action_held,0,sizeof(action_held));
    csmemset(action_unit,0xff,sizeof(action_unit));
    csmemset(action_blocked,0,sizeof(action_blocked));csmemset(action_logged,0,sizeof(action_logged));
    csmemset(patrol_units,0xff,sizeof(patrol_units));csmemset(patrol_valid,0,sizeof(patrol_valid));
    patrol_rotation=0;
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
    engine.allow_pick_up=allow_pick_up;
    engine.get_player_score=score;engine.format_player_score=score_text;
    engine.format_team_name=team_text;engine.format_score_name=score_name;
    engine.format_message=NULL;engine.did_player_win=winner;
    return &engine;
}
int bomb_hud_progress(long index)
{
    if(!bomb_enabled()||state.actor_slot!=DATUM_INDEX_TO_ABSOLUTE_INDEX(index)||state.actor_slot<0)return -1;
    return state.progress*100/(state.phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS);
}
void bomb_format_title(long index,wchar_t *title)
{
    struct player_datum *p=player_try_and_get(index);
    struct unit_datum *u=living(p);
    long distance[2]={0,0};
    int i;
    long ticks=MAX(0,(state.phase==BOMB_PLANTED?BOMB_FUSE_TICKS:BOMB_ROUND_TICKS)-(game_time_get()-state.phase_tick));
    wchar_t const *task=state.phase==BOMB_PLANTED?L"DEFEND BOMB":L"PLANT AT A OR B";
    if(p&&p->team_index!=state.attack_team)task=state.phase==BOMB_PLANTED?L"HOLD X 5s TO DEFUSE":L"DEFEND A AND B";
    else if(state.phase==BOMB_ACTIVE&&state.carrier_slot==DATUM_INDEX_TO_ABSOLUTE_INDEX(index))
        task=bomb_slot(u)!=NONE && u->unit.current_weapon_index==bomb_slot(u)?
            L"BOMB: HOLD X 5s AT A/B":L"BOMB: HOLD X 5s AT A/B (AUTO READY)";
    if(state.phase==BOMB_FINISHED)
        usnprintf(title,80,state.reason==BOMB_ABORTED?L"Bomb Run unavailable: check map assets and teams":L"Bomb Run finished | Red %d - Blue %d",state.score[0],state.score[1]);
    else if(state.phase==BOMB_WAITING)
        usnprintf(title,80,L"Bomb Run %d/%d | Preparing teams",state.round_index+1,BOMB_ROUNDS);
    else if(state.phase==BOMB_INTERMISSION)
        usnprintf(title,80,L"Round complete | Red %d - Blue %d | Switching",state.score[0],state.score[1]);
    else if(state.actor_slot>=0)
        usnprintf(title,80,L"%s %d%% | %ld:%02ld | R%d B%d",state.phase==BOMB_PLANTED?L"DEFUSING":L"PLANTING",
            state.progress*100/(state.phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS),
            ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    else if(state.phase==BOMB_PLANTED)
        usnprintf(title,80,L"%s AT %s | %ld:%02ld | R%d B%d",task,
            state.planted_site==0?L"A":L"B",ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    else usnprintf(title,80,L"%s | %ld:%02ld | R%d B%d",task,ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    if(state.phase==BOMB_ACTIVE && state.actor_slot<0 && u && state.site_count==2) {
        for(i=0;i<2;i++) {
            real x=u->object.position.x-state.sites[i][0],y=u->object.position.y-state.sites[i][1];
            real z=u->object.position.z-state.sites[i][2];
            distance[i]=(long)(sqrt(x*x+y*y+z*z)*3.048f);
        }
        usnprintf(title,80,L"%s | A:%ldm B:%ldm | %ld:%02ld | R%d B%d",task,
            distance[0],distance[1],ticks/1800,(ticks/30)%60,state.score[0],state.score[1]);
    }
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
