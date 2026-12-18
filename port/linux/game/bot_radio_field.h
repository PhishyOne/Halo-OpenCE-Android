/* Orders 16..31. Use the caller's view at recognition time, never hidden
 * enemy positions. Keep stance and fire discipline separate from movement. */
enum {
    RADIO_LEFT=16, RADIO_RIGHT, RADIO_BACK, RADIO_MARK, RADIO_COVER,
    RADIO_LOW, RADIO_UP, RADIO_SILENT, RADIO_FIRE, RADIO_RELOAD, RADIO_FLIP,
    RADIO_WATCH_LEFT, RADIO_WATCH_RIGHT, RADIO_WATCH_BACK, RADIO_WATCH_FRONT, RADIO_VIP
};

static boolean radio_vip(struct player_datum *p,real_point3d *goal)
{
    struct data_iterator it;
    struct player_datum *other;
    if (!vip_enabled()) return FALSE;
    data_iterator_new(&it,player_data);
    while ((other=(struct player_datum *)data_iterator_next(&it))!=NULL) {
        if (other!=p && !other->quit_out_of_game && other->unit_index!=NONE &&
            other->team_index==p->team_index && vip_player_is_vip(it.datum_index)) {
            *goal=object_get(other->unit_index)->object.position;
            return TRUE;
        }
    }
    return FALSE;
}

static boolean radio_field_goal(struct bots_bot *bot,struct player_datum *leader,short order)
{
    real_point3d here=object_get(bot->unit_index)->object.position;
    real_point3d goal=object_get(leader->unit_index)->object.position,ground,route;
    real_vector3d aim;
    real yaw,x,y;
    int i;
    if (order==RADIO_VIP) return radio_vip(player_get(bot->player_index),&bot->radio_point);
    if (order==RADIO_FLIP) {
        long index=radio_nearby_hog(leader);
        struct unit_datum *hog=radio_hog(index);
        real distance;
        if (!hog || !config_boolean("bots.vehicle_seats") || !bots_vehicle_can_flip(index) ||
            bots_vehicle_flip_reserved(bot,index) ||
            magnitude_squared3d(&hog->object.translational_velocity)>=.0004f)
            return FALSE;
        goal=hog->object.position;
        x=here.x-goal.x;
        y=here.y-goal.y;
        distance=(real)sqrt(x*x+y*y);
        if (distance>BOTS_VEHICLE_SEEK_RADIUS) return FALSE;
        goal.x+=distance>.05f ? x/distance*BOTS_VEHICLE_FLIP_APPROACH_RADIUS : BOTS_VEHICLE_FLIP_APPROACH_RADIUS;
        if (distance>.05f) goal.y+=y/distance*BOTS_VEHICLE_FLIP_APPROACH_RADIUS;
        if (!bots_objective_route(&here,&goal,&bot->radio_point)) return FALSE;
        bot->radio_vehicle=index;
        return TRUE;
    }
    if (order==RADIO_COVER) {
        real_point3d threat=bot->target_last_position;
        if (bot->target_player_index==NONE || game_time_get()-bot->target_seen_tick>5*TICKS_PER_SECOND)
            return FALSE;
        threat.z+=.55f;
        for (i=0;i<8;i++) {
            if (bots_objective_cover(&here,i,&goal) && bots_vip_screened(&goal,&threat) &&
                bots_objective_route(&here,&goal,&bot->radio_point)) return TRUE;
        }
        return FALSE;
    }
    unit_get_aiming_vector(leader->unit_index,&aim);
    yaw=(real)atan2(aim.j,aim.i);
    if (order>=RADIO_WATCH_LEFT && order<=RADIO_WATCH_FRONT) {
        bot->radio_yaw=yaw+(order==RADIO_WATCH_LEFT ? BOTS_PI*.5f :
            order==RADIO_WATCH_RIGHT ? -BOTS_PI*.5f : order==RADIO_WATCH_BACK ? BOTS_PI : 0);
        return TRUE;
    }
    if (order==RADIO_MARK) {
        struct collision_result hit;
        unit_get_camera_position(leader->unit_index,&goal);
        aim.i*=60; aim.j*=60; aim.k*=60;
        if (!collision_test_vector(FLAG(_collision_test_structure_bit) |
            FLAG(_collision_test_front_facing_surfaces_bit),&goal,&aim,leader->unit_index,&hit))
            return radio_decline(bot,RADIO_NO_MARK);
        /* Stand off walls. A failed search can still write its floor point,
         * so do not overwrite an earlier accepted destination on failure. */
        goal=hit.point;
        goal.x+=hit.plane.n.i*.6f;
        goal.y+=hit.plane.n.j*.6f;
        if (!bots_vip_floor(&goal,&ground))
            return radio_decline(bot,RADIO_NO_MARK);
        if (!bots_objective_route(&here,&ground,&route))
            return radio_decline(bot,RADIO_NO_ROUTE);
        bot->radio_point=route;
        return TRUE;
    } else {
        real forward=order==RADIO_BACK ? -4.f : 3.f;
        real left=order==RADIO_LEFT ? 5.f : order==RADIO_RIGHT ? -5.f : 0.f;
        x=(real)cos(yaw);y=(real)sin(yaw);
        goal.x+=forward*x-left*y;
        goal.y+=forward*y+left*x;
    }
    if (!bots_vip_floor(&goal,&ground) || !bots_objective_route(&here,&ground,&route))
        return radio_decline(bot,RADIO_NO_ROUTE);
    bot->radio_point=route;
    return TRUE;
}

static void radio_restrict_fire(struct bots_bot *bot,struct bots_tick *tick)
{
    if (tick->now<bot->quiet_until || bot->reload_requested)
        tick->flags&=~(FLAG(_unit_control_weapon_primary_trigger_bit) |
            FLAG(_unit_control_weapon_secondary_trigger_bit) | FLAG(_unit_control_throw_grenade_bit) |
            FLAG(_unit_control_use_equipment_bit));
}

static void radio_controls(struct bots_bot *bot,struct bots_tick *tick)
{
    radio_restrict_fire(bot,tick);
    if (bot->reload_requested) {
        tick->flags|=FLAG(_unit_control_weapon_reload_bit);
        bot->reload_requested=FALSE;
    }
    if (tick->now<bot->low_until) tick->flags|=FLAG(_unit_control_crouch_modifier_bit);
    if (bot->radio_order>=RADIO_WATCH_LEFT && bot->radio_order<=RADIO_WATCH_FRONT &&
        (bot->target_player_index==NONE || tick->now-bot->target_seen_tick>TICKS_PER_SECOND/2)) {
        bot->yaw=bot->radio_yaw;
        bot->pitch=0;
    }
}
