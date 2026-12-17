/* Short host-side orders, bound to one life of both players. */
static void radio_cancel_order(struct bots_bot *bot)
{
    if (!bot->radio_order) return;
    if (bot->radio_order>=RADIO_BOARD && bot->radio_order<=RADIO_ROLL) {
        bot->vehicle_index=NONE;
        bot->vehicle_seat_index=NONE;
        bot->driver_seat_reserved=FALSE;
    }
    bot->radio_order=0;
    bot->goal_kind=_bots_goal_none;
    bot->path.valid=FALSE;
}

static boolean radio_duty_allows(long index,struct player_datum *p,short order)
{
    if (order==RADIO_EXIT) return TRUE;
    return !bomb_enabled() && !vip_bot_evading(index) &&
        (!bots_carries_objective(p,index) || (order==5 && vip_player_is_vip(index)));
}

boolean bots_radio_order(long slot,long player_index,long caller,short order)
{
    struct bots_bot *bot;
    struct player_datum *player,*leader;
    long now=game_time_get(),parent;
    if (slot<0 || slot>=BOTS_MAXIMUM || order<4 || order>RADIO_ADVANCE) return FALSE;
    bot=&bots_globals.bots[slot];
    if (bot->player_index!=player_index || bot->unit_index==NONE) return FALSE;
    player=player_get(player_index);
    leader=player_get(caller);
    if (!leader || !player || player->unit_index!=bot->unit_index ||
        leader->unit_index==NONE || player->team_index!=leader->team_index ||
        (bot->radio_order && bot->radio_caller!=caller && now<bot->radio_until)) return FALSE;
    if (order==6) {
        if (!bot->radio_order) return FALSE;
        radio_cancel_order(bot);
        return TRUE;
    }
    if (!radio_duty_allows(player_index,player,order)) return FALSE;
    parent=object_get(player->unit_index)->object.parent_object_index;
    if (order>=RADIO_BOARD && order<=RADIO_ROLL) {
        if (!radio_pick_crew(bot,leader,order)) return FALSE;
    } else if (parent!=NONE || (order>=RADIO_RALLY && !radio_destination(bot,leader,order)))
        return FALSE;
    radio_cancel_order(bot);
    bot->vehicle_index=NONE;
    bot->vehicle_seat_index=NONE;
    bot->driver_seat_reserved=FALSE;
    bot->goal_kind=_bots_goal_none;
    bot->path.valid=FALSE;
    bot->radio_order=order;
    bot->radio_caller=caller;
    bot->radio_life=leader->unit_index;
    bot->radio_until=now+TICKS_PER_SECOND*(order==5 ? 8 : order==RADIO_STOP ? 30 :
        order>=RADIO_BOARD && order<=RADIO_DRIVE ? 20 : 15);
    return TRUE;
}

/* Return 1 to wait, 2 for a moving path, 0 to resume normal AI. */
static int radio_movement(struct bots_bot *bot,struct bots_tick *tick)
{
    struct data_iterator it;
    struct player_datum *p;
    real_point3d point;
    long surface;
    if (!bot->radio_order) return 0;
    if (tick->now<bot->radio_until && radio_duty_allows(bot->player_index,tick->player,bot->radio_order)) {
        data_iterator_new(&it,player_data);
        while ((p=(struct player_datum *)data_iterator_next(&it))!=NULL) {
            if (it.datum_index!=bot->radio_caller || p->quit_out_of_game ||
                p->unit_index!=bot->radio_life || p->team_index!=tick->player->team_index)
                continue;
            if (bot->radio_order>=RADIO_BOARD && bot->radio_order<=RADIO_ROLL) {
                int move=radio_crew_tick(bot,tick);
                if (move) return move;
                break;
            }
            if (tick->object->object.parent_object_index!=NONE) break;
            if (bot->radio_order==5) return 1;
            point=bot->radio_order>=RADIO_RALLY ? bot->radio_point : object_get(p->unit_index)->object.position;
            if (bots_distance3d(&point,&tick->position)<(bot->radio_order==4 ? 1.8f : .85f)) return 1;
            surface=bots_surface_below(&point,&point);
            if (surface==NONE) break;
            bots_set_goal(bot,_bots_goal_objective,&point,surface);
            return 2;
        }
    }
    radio_cancel_order(bot);
    return 0;
}
