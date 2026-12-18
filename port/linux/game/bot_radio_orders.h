/* Host-side orders are bound to one life of both players. */
#include "radio_codes.h"
enum { RADIO_FOLLOW=4 };

static boolean radio_order_active(struct bots_bot const *bot,long now)
{
    return bot->radio_order==RADIO_FOLLOW || (bot->radio_order && now<bot->radio_until);
}

/* When trailing a moving squadmate, leave room without reversing down the
 * corridor. Keep the usual yielding rule for crossing and head-on traffic. */
static boolean radio_follow_pace(struct bots_bot const *bot,struct bots_bot const *other,
    struct bots_tick *tick,real distance,real speed,real vx,real vy)
{
    if (bot->radio_order!=RADIO_FOLLOW || other->radio_order!=RADIO_FOLLOW ||
        bot->radio_caller!=other->radio_caller || bot->radio_life!=other->radio_life ||
        vx*(real)cos(tick->move_direction)+vy*(real)sin(tick->move_direction)<.7f*speed)
        return FALSE;
    if (distance<.55f) tick->moving=FALSE;
    else if (tick->throttle_scale>.75f) tick->throttle_scale=.75f;
    return TRUE;
}

static void radio_cancel_order(struct bots_bot *bot)
{
    if (!bot->radio_order) return;
    if ((bot->radio_order>=RADIO_BOARD && bot->radio_order<=RADIO_ROLL) || bot->radio_order==RADIO_FLIP) {
        bot->vehicle_index=NONE;
        bot->vehicle_seat_index=NONE;
        bot->driver_seat_reserved=FALSE;
    }
    bot->radio_order=0;
    bot->goal_kind=_bots_goal_none;
    bot->path.valid=FALSE;
}

static void radio_reset(struct bots_bot *bot)
{
    radio_cancel_order(bot);
    bot->quiet_until=bot->low_until=0;
    bot->reload_requested=FALSE;
}

static boolean radio_busy(struct bots_bot *bot,long now)
{
    return radio_order_active(bot,now) || now<bot->quiet_until ||
        now<bot->low_until || bot->reload_requested;
}

static boolean radio_duty_allows(long index,struct player_datum *p,short order)
{
    if (order==RADIO_EXIT) return TRUE;
    return !bomb_enabled() && !vip_bot_evading(index) &&
        (!bots_carries_objective(p,index) || (order==5 && vip_player_is_vip(index)));
}

#include "bot_radio_squad.h"

static boolean radio_driving_to_mark(struct bots_bot *bot,long vehicle,long now)
{
    return bot->radio_order==RADIO_MARK && bot->radio_vehicle==vehicle &&
        vehicle!=NONE && radio_order_active(bot,now);
}

static boolean radio_issue(long slot,long player_index,long caller,short order,long ordinal)
{
    struct bots_bot *bot;
    struct player_datum *player,*leader;
    long now=game_time_get(),parent;
    if (slot<0 || slot>=BOTS_MAXIMUM || order<RADIO_FOLLOW ||
        (order>RADIO_VIP && order!=RADIO_SPREAD && order!=RADIO_DEFEND)) return FALSE;
    bot=&bots_globals.bots[slot];
    bot->radio_problem=0;
    if (bot->player_index!=player_index || bot->unit_index==NONE) return FALSE;
    player=player_get(player_index);
    leader=player_get(caller);
    if (!leader || !player || player->unit_index!=bot->unit_index ||
        leader->unit_index==NONE || player->team_index!=leader->team_index) return FALSE;
    radio_squad_refresh(bot,player);
    if (bot->squad_member && bot->squad_leader!=caller)
        return radio_decline(bot,RADIO_OTHER_LEADER);
    if (radio_busy(bot,now) && bot->radio_caller!=caller)
        return radio_decline(bot,RADIO_OTHER_ORDER);
    if (ordinal>=0 && !bots_radio_member(slot,player_index,caller)) return FALSE;
    if (order==6) {
        if (!radio_busy(bot,now)) return FALSE;
        radio_reset(bot);
        return TRUE;
    }
    if (!radio_duty_allows(player_index,player,order)) return radio_decline(bot,RADIO_DUTY);
    parent=object_get(player->unit_index)->object.parent_object_index;
    if (order==RADIO_DRIVE && parent!=NONE) {
        struct unit_datum *v=radio_hog(parent);
        if (v && v->unit.driver_object_index==bot->unit_index)
            order=RADIO_ROLL;
    }
    /* Do not move seated crew around when the rest of the squad loads up. */
    if (ordinal>=0 && order==RADIO_BOARD && parent!=NONE) return FALSE;
    if (bot->radio_order==RADIO_DRIVE && radio_order_active(bot,now) &&
        parent==NONE && (order==RADIO_MARK || (ordinal>=0 && order==RADIO_BOARD)))
        return radio_decline(bot,RADIO_BOARDING);
    if (order>=RADIO_LOW && order<=RADIO_RELOAD) {
        if (parent!=NONE && order!=RADIO_FIRE && order!=RADIO_SILENT) return FALSE;
        if (order==RADIO_RELOAD && bots_current_weapon(unit_get(bot->unit_index))==NONE) return FALSE;
        if (order==RADIO_LOW) bot->low_until=now+10*TICKS_PER_SECOND;
        if (order==RADIO_UP) bot->low_until=0;
        if (order==RADIO_SILENT) bot->quiet_until=now+20*TICKS_PER_SECOND;
        if (order==RADIO_FIRE) bot->quiet_until=0;
        if (order==RADIO_RELOAD) bot->reload_requested=TRUE;
        bot->radio_caller=caller;
        bot->radio_life=leader->unit_index;
        return TRUE;
    }
    if (order==RADIO_SPREAD || order==RADIO_DEFEND) {
        if (ordinal<0 || parent!=NONE || !radio_sector(bot,leader,order,ordinal)) return FALSE;
    } else if (order==RADIO_MARK) {
        if (parent!=NONE) {
            struct unit_datum *v=radio_hog(parent);
            if (!v || v->unit.driver_object_index!=bot->unit_index)
                return radio_decline(bot,RADIO_WRONG_DRIVER);
            if (!config_boolean("bots.vehicle_driving") || !config_boolean("bots.vehicle_seats"))
                return radio_decline(bot,RADIO_DISABLED);
            if (v->object.up.k<.4f) return radio_decline(bot,RADIO_FLIPPED);
        }
        if (!radio_field_goal(bot,leader,order)) return FALSE;
        bot->radio_vehicle=parent;
    } else if (order>=RADIO_LEFT) {
        if (parent!=NONE || !radio_field_goal(bot,leader,order)) return FALSE;
    } else if (order>=RADIO_BOARD && order<=RADIO_ROLL) {
        if (!radio_pick_crew(bot,leader,order)) return FALSE;
    } else if (parent!=NONE) return radio_decline(bot,RADIO_SEATED);
    else if (order>=RADIO_RALLY && !radio_destination(bot,leader,order))
        return radio_decline(bot,RADIO_NO_MARK);
    radio_cancel_order(bot);
    bot->vehicle_index=NONE;
    bot->vehicle_seat_index=NONE;
    bot->driver_seat_reserved=FALSE;
    bot->goal_kind=_bots_goal_none;
    bot->path.valid=FALSE;
    bot->radio_order=order;
    bot->radio_caller=caller;
    bot->radio_life=leader->unit_index;
    bot->radio_until=order==RADIO_FOLLOW ? 0 : now+TICKS_PER_SECOND*(order==5 ? 8 :
        (order==RADIO_STOP || order==RADIO_DEFEND || order==RADIO_MARK || order==RADIO_RALLY) ? 30 :
        order>=RADIO_BOARD && order<=RADIO_DRIVE ? 20 : 15);
    return TRUE;
}

boolean bots_radio_order(long slot,long index,long caller,short order)
{
    return radio_issue(slot,index,caller,order,-1);
}

boolean bots_radio_group_order(long slot,long index,long caller,short order,long ordinal)
{
    if (ordinal<0 || ordinal>=BOTS_MAXIMUM || !radio_group_command(order) ||
        !bots_radio_member(slot,index,caller)) return FALSE;
    return radio_issue(slot,index,caller,order,ordinal);
}

/* Return 1 to wait, 2 for a moving path, 0 to resume normal AI. */
static int radio_movement(struct bots_bot *bot,struct bots_tick *tick)
{
    struct data_iterator it;
    struct player_datum *p;
    real_point3d point;
    long surface;
    if (bot->radio_order && (!radio_order_active(bot,tick->now) ||
        !radio_duty_allows(bot->player_index,tick->player,bot->radio_order))) radio_cancel_order(bot);
    if (radio_busy(bot,tick->now)) {
        data_iterator_new(&it,player_data);
        while ((p=(struct player_datum *)data_iterator_next(&it))!=NULL) {
            if (it.datum_index!=bot->radio_caller || p->quit_out_of_game ||
                p->unit_index!=bot->radio_life || p->team_index!=tick->player->team_index)
                continue;
            if (!bot->radio_order) return 0;
            if (bot->radio_order==RADIO_FLIP) {
                if (tick->object->object.parent_object_index!=NONE ||
                    !bots_vehicle_can_flip(bot->radio_vehicle) ||
                    bots_vehicle_flip_reserved(bot,bot->radio_vehicle)) break;
                if (bot->vehicle_index!=NONE && bot->goal_kind==_bots_goal_vehicle_flip) return 2;
                surface=bots_surface_below(&bot->radio_point,&point);
                if (surface==NONE) break;
                bot->vehicle_index=bot->radio_vehicle;
                bots_set_goal(bot,_bots_goal_vehicle_flip,&point,surface);
                return 2;
            }
            if (bot->radio_order>=RADIO_BOARD && bot->radio_order<=RADIO_ROLL) {
                int move=radio_crew_tick(bot,tick);
                if (move) return move;
                break;
            }
            if (bot->radio_order==RADIO_MARK && bot->radio_vehicle!=NONE) {
                long parent=tick->object->object.parent_object_index;
                struct unit_datum *v=radio_hog(parent);
                if (!v || !radio_driving_to_mark(bot,parent,tick->now) ||
                    v->unit.driver_object_index!=bot->unit_index) break;
                if (bots_distance3d(&v->object.position,&bot->radio_point)<2.5f) {
                    bot->radio_order=RADIO_STOP;
                    bot->radio_until=tick->now+30*TICKS_PER_SECOND;
                    return 1;
                }
                return 2; /* Normal driving controls steer toward the mark. */
            }
            if (tick->object->object.parent_object_index!=NONE) break;
            if (bot->radio_order==5 || (bot->radio_order>=RADIO_WATCH_LEFT &&
                bot->radio_order<=RADIO_WATCH_FRONT)) return 1;
            if (bot->radio_order==RADIO_VIP && !radio_vip(tick->player,&bot->radio_point)) break;
            point=bot->radio_order>=RADIO_RALLY ? bot->radio_point : object_get(p->unit_index)->object.position;
            if (bots_distance3d(&point,&tick->position)<(bot->radio_order==RADIO_FOLLOW || bot->radio_order==RADIO_VIP ? 1.8f : .85f)) return 1;
            surface=bots_surface_below(&point,&point);
            if (bot->radio_order==RADIO_FOLLOW) {
                /* A jump or drop can briefly put the leader over empty space.
                 * Wait and sample again without losing the assignment. */
                if (surface==NONE) return 1;
                /* Refresh a reached waypoint even when the leader moved less
                 * than the normal goal reuse threshold on the same surface. */
                if (bot->goal_kind==_bots_goal_objective &&
                    bots_distance3d(&bot->goal_point,&tick->position)<1.f)
                    bot->goal_kind=_bots_goal_none;
            }
            if (surface==NONE && (bot->radio_order==RADIO_MARK || bot->radio_order==RADIO_RALLY))
                return 1;
            if (surface==NONE) break;
            bots_set_goal(bot,_bots_goal_objective,&point,surface);
            return 2;
        }
    }
    radio_reset(bot);
    return 0;
}
