/* Included from bots.c. The role is fixed when the host accepts the call.
 * Never substitute a different hog or seat if a teammate gets there first. */
enum { RADIO_BOARD=7, RADIO_GUN, RADIO_PASSENGER, RADIO_DRIVE, RADIO_EXIT,
       RADIO_STOP, RADIO_ROLL, RADIO_RALLY, RADIO_ADVANCE };

static struct unit_datum *radio_hog(long index)
{
    struct unit_datum *v;
    char const *tag;
    if (index==NONE) return NULL;
    v=(struct unit_datum *)object_try_and_get_and_verify_type(index,_object_mask_vehicle);
    if (!v || TEST_FLAG(v->object.damage_flags,_object_dead_bit)) return NULL;
    tag=tag_get_name(v->definition_index);
    return tag && strstr(tag,"warthog") ? v : NULL;
}

static int radio_role(long index,short seat)
{
    return unit_seat_is_driver(index,seat) ? RADIO_DRIVE :
           unit_seat_is_gunner(index,seat) ? RADIO_GUN : RADIO_PASSENGER;
}

static long radio_nearby_hog(struct player_datum *leader)
{
    struct object_iterator it;
    struct unit_datum *u=unit_get(leader->unit_index);
    real closest=6.0f;
    long target=u->object.parent_object_index;
    if (target!=NONE) return target;
    object_iterator_new(&it,_object_mask_vehicle,0);
    while (object_iterator_next(&it)) {
        struct unit_datum *v=radio_hog(it.index);
        real d;
        if (!v) continue;
        d=bots_distance3d(&u->object.position,&v->object.position);
        if (d<closest) { target=it.index; closest=d; }
    }
    return target;
}

static boolean radio_pick_crew(struct bots_bot *bot,struct player_datum *leader,short order)
{
    struct unit_datum *u=unit_get(bot->unit_index),*v;
    long parent=u->object.parent_object_index;
    long target=parent!=NONE ? parent : radio_nearby_hog(leader);
    short i,best=NONE;
    struct unit_definition *def;
    if (!config_boolean("bots.vehicle_seats") || !(v=radio_hog(target))) return FALSE;
    if (order>=RADIO_EXIT) {
        if (parent==NONE || (order!=RADIO_EXIT &&
            (v->unit.driver_object_index!=bot->unit_index || !config_boolean("bots.vehicle_driving"))))
            return FALSE;
    } else {
        if (v->object.up.k<.4f || bots_distance3d(&u->object.position,&v->object.position)>32.f)
            return FALSE;
        if (parent!=NONE && (order==RADIO_BOARD || order==radio_role(target,u->unit.parent_seat_index)))
            return FALSE;
        def=unit_definition_get(v->definition_index);
        for (i=0;i<def->unit.seats.count;i++) {
            int role=radio_role(target,i);
            real_point3d entrance,ground;
            boolean gunner;
            if (order==RADIO_BOARD ? role==RADIO_DRIVE : role!=order) continue;
            if (radio_reserved(bot,target,i) ||
                !bots_seat_available(bot->unit_index,target,i,&entrance,&gunner,TRUE) ||
                bots_surface_below(&entrance,&ground)==NONE) continue;
            if (role==RADIO_DRIVE && (bots_vehicle_driver_claimed(bot,target) ||
                    bots_vehicle_driver_limit_reached(bot))) continue;
            best=i;
            if (role==RADIO_GUN) break;
        }
        if (best==NONE) return FALSE;
    }
    bot->radio_vehicle=target;
    bot->radio_seat=best;
    return TRUE;
}

/* Called only after checking the caller's identity and current life. */
static int radio_crew_tick(struct bots_bot *bot,struct bots_tick *tick)
{
    long target=bot->radio_vehicle;
    struct unit_datum *v=radio_hog(target);
    long parent=tick->object->object.parent_object_index;
    short order=bot->radio_order,seat=bot->radio_seat;
    real_point3d entrance,ground;
    boolean gunner;
    long surface;
    if (!v || (parent!=NONE && parent!=target)) return 0;
    if (order==RADIO_STOP || order==RADIO_ROLL) {
        if (parent==NONE || v->unit.driver_object_index!=bot->unit_index) return 0;
        bot->driver_progress_tick=tick->now;
        bot->driver_reverse_until_tick=0;
        return order==RADIO_STOP ? 1 : 0;
    }
    if (order==RADIO_EXIT && parent==NONE) {
        bot->driver_vehicle_index=NONE;
        bot->vehicle_ignore_index=target;
        bot->vehicle_ignore_until_tick=tick->now+TICKS_PER_SECOND*12;
        bot->next_vehicle_scan_tick=bot->vehicle_ignore_until_tick;
        return 0;
    }
    if (order!=RADIO_EXIT) {
        if (parent!=NONE && tick->unit->unit.parent_seat_index==seat) return 0;
        if (!bots_seat_available(bot->unit_index,target,seat,&entrance,&gunner,TRUE)) return 0;
    }
    if (parent!=NONE) {
        /* Send the same edge as a player's exit button. Wait for the
         * animation, then approach the other entrance for a role change. */
        if (tick->now>=bot->vehicle_press_tick) {
            tick->action->control_flags=FLAG(_unit_control_action_bit)|FLAG(UNIT_CONTROL_PORT_ACTION_ONLY_BIT);
            bot->vehicle_press_tick=tick->now+TICKS_PER_SECOND;
        }
        return 1;
    }
    if (bots_distance3d(&tick->position,&v->object.position)>36.f) return 0;
    surface=bots_surface_below(&entrance,&ground);
    if (surface==NONE) return 0;
    bot->vehicle_index=target;
    bot->vehicle_seat_index=seat;
    bot->driver_seat_reserved=unit_seat_is_driver(target,seat);
    bots_set_goal(bot,_bots_goal_vehicle,&ground,surface);
    bot->goal_point=ground;
    return 2;
}

static boolean radio_destination(struct bots_bot *bot,struct player_datum *leader,short order)
{
    struct unit_datum *u=unit_get(leader->unit_index);
    real_point3d goal=u->object.position;
    if (order==RADIO_ADVANCE) {
        real_vector3d aim;
        unit_get_aiming_vector(leader->unit_index,&aim);
        goal.x+=6.f*aim.i;
        goal.y+=6.f*aim.j;
    }
    return bots_surface_below(&goal,&bot->radio_point)!=NONE;
}
