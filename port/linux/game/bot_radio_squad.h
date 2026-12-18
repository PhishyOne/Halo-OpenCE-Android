/* Assignment belongs to this match's player datums. Orders still belong to
 * one life. A respawn alone must neither erase a squad nor replay an order. */
static void radio_leave_squad(struct bots_bot *bot)
{
    if (bot->radio_caller==bot->squad_leader) radio_reset(bot);
    bot->squad_member=FALSE;
}

static void radio_squad_refresh(struct bots_bot *bot,struct player_datum *player)
{
    struct player_datum *leader;
    if (!bot->squad_member) return;
    leader=player_try_and_get(bot->squad_leader);
    if (!leader || leader->quit_out_of_game || player->quit_out_of_game ||
        leader->team_index!=bot->squad_team || player->team_index!=bot->squad_team)
        radio_leave_squad(bot);
}

boolean bots_radio_member(long slot,long index,long caller)
{
    struct bots_bot *bot;
    if (slot<0 || slot>=BOTS_MAXIMUM) return FALSE;
    bot=&bots_globals.bots[slot];
    return bot->player_index==index && bot->squad_member && bot->squad_leader==caller;
}

/* Returns a single reply line. Joining never changes movement. */
int bots_radio_assignment(long slot,long index,long caller,short request)
{
    struct bots_bot *bot;
    struct player_datum *leader,*player;
    if (slot<0 || slot>=BOTS_MAXIMUM) return 15;
    bot=&bots_globals.bots[slot];
    bot->radio_problem=0;
    if (bot->player_index!=index || bot->unit_index==NONE) return 15;
    player=player_try_and_get(index);
    leader=player_try_and_get(caller);
    if (!leader || !player || player->quit_out_of_game || leader->quit_out_of_game ||
        player->unit_index!=bot->unit_index || leader->unit_index==NONE ||
        leader->team_index!=player->team_index) return 15;
    radio_squad_refresh(bot,player);
    if (request==RADIO_MEMBER)
        return bots_radio_member(slot,index,caller) ? RADIO_LINE_JOIN : RADIO_LINE_OUT;
    if (request==RADIO_LEAVE) {
        if (!bots_radio_member(slot,index,caller)) return RADIO_LINE_OUT;
        radio_leave_squad(bot);
        return RADIO_LINE_LEAVE;
    }
    if (request!=RADIO_JOIN) return 15;
    if (bot->squad_member && bot->squad_leader!=caller) {
        bot->radio_problem=RADIO_OTHER_LEADER;
        return 15;
    }
    if (radio_busy(bot,game_time_get()) && bot->radio_caller!=caller) {
        bot->radio_problem=RADIO_OTHER_ORDER;
        return 15;
    }
    bot->squad_member=TRUE;
    bot->squad_leader=caller;
    bot->squad_team=player->team_index;
    return RADIO_LINE_JOIN;
}

void bots_radio_disband(long caller)
{
    long i;
    for (i=0;i<BOTS_MAXIMUM;i++) {
        struct bots_bot *bot=&bots_globals.bots[i];
        if (bot->squad_member && bot->squad_leader==caller) radio_leave_squad(bot);
    }
}

/* Alternate sides first, then fill concentric rings. Probe a shorter offset
 * if the intended point is across a wall or a drop. The usual path follower
 * handles the route, without a synchronous full-map search per member. */
static boolean radio_sector(struct bots_bot *bot,struct player_datum *leader,
    short order,long ordinal)
{
    static const int sectors[8]={2,6,0,4,1,5,3,7};
    real_vector3d aim;
    real_point3d center=object_get(leader->unit_index)->object.position;
    real_point3d goal,ground,eye;
    real angle,radius;
    int i;
    unit_get_aiming_vector(leader->unit_index,&aim);
    angle=(real)atan2(aim.j,aim.i)+sectors[ordinal%8]*BOTS_PI*.25f;
    radius=(order==RADIO_SPREAD ? 4.f : 2.f)+(ordinal/8)*1.4f;
    for (i=0;i<3;i++,radius*=.65f) {
        goal=center;
        goal.x+=radius*(real)cos(angle);
        goal.y+=radius*(real)sin(angle);
        if (!bots_vip_floor(&goal,&ground) || fabs(ground.z-center.z)>1.4f) continue;
        eye=ground;
        eye.z+=.55f;
        if (bots_vip_screened(&center,&eye)) continue;
        bot->radio_point=ground;
        return TRUE;
    }
    return FALSE;
}
