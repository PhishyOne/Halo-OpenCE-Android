/* Android host only. A brief radio request never survives a life or
 * takes priority over the VIP's escape, a carried objective or a vehicle. */
static void radio_cancel_order(struct bots_bot *bot)
{
    if (!bot->radio_order) return;
    bot->radio_order = 0;
    bot->goal_kind = _bots_goal_none;
    bot->path.valid = FALSE;
}

boolean bots_radio_order(long slot, long player_index, long caller, short order)
{
    struct bots_bot *bot;
    struct player_datum *player, *leader;
    if (slot < 0 || slot >= BOTS_MAXIMUM || order < 4 || order > 6) return FALSE;
    bot = &bots_globals.bots[slot];
    if (bot->player_index != player_index || bot->unit_index == NONE) return FALSE;
    player = player_get(player_index);
    leader = player_get(caller);
    if (!leader || !player || player->unit_index != bot->unit_index ||
        leader->unit_index == NONE || player->team_index != leader->team_index ||
        (bot->radio_order && bot->radio_caller != caller && game_time_get() < bot->radio_until))
        return FALSE;
    if (order == 6)
    {
        if (!bot->radio_order) return FALSE;
        radio_cancel_order(bot);
        return TRUE;
    }
    if (bomb_enabled() || vip_bot_evading(player_index) ||
        (bots_carries_objective(player,player_index) && !(order == 5 && vip_player_is_vip(player_index))) ||
        object_get(player->unit_index)->object.parent_object_index != NONE)
        return FALSE;
    bot->radio_order = order;
    bot->radio_caller = caller;
    bot->radio_life = leader->unit_index;
    bot->radio_until = game_time_get() + TICKS_PER_SECOND * (order == 5 ? 8 : 15);
    return TRUE;
}

/* Return 1 for a deliberate stop, 2 for a moving path, 0 for normal AI. */
static int radio_movement(struct bots_bot *bot, struct bots_tick *tick)
{
    struct data_iterator it;
    struct player_datum *p;
    real_point3d point;
    long surface;
    if (!bot->radio_order) return 0;
    if (tick->now < bot->radio_until && !vip_bot_evading(bot->player_index) &&
        (!bots_carries_objective(tick->player,bot->player_index) ||
            (bot->radio_order == 5 && vip_player_is_vip(bot->player_index))) &&
        tick->object->object.parent_object_index == NONE)
    {
        data_iterator_new(&it,player_data);
        while ((p=(struct player_datum *)data_iterator_next(&it)) != NULL)
        {
            if (it.datum_index != bot->radio_caller || p->quit_out_of_game ||
                p->unit_index != bot->radio_life || p->team_index != tick->player->team_index)
                continue;
            if (bot->radio_order == 5) return 1;
            point=object_get(p->unit_index)->object.position;
            if (bots_distance3d(&point,&tick->position)<1.8f) return 1;
            surface=bots_surface_below(&point,&point);
            if (surface == NONE) break;
            bots_set_goal(bot,_bots_goal_objective,&point,surface);
            return 2;
        }
    }
    radio_cancel_order(bot);
    return 0;
}
