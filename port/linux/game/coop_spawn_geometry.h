/* Floor-supported network co-op spawns. A clear capsule in a BSP cluster
 * alone may be above a tunnel roof or over a cliff. Never search upward. */
#ifndef HALO_COOP_SPAWN_GEOMETRY_H
#define HALO_COOP_SPAWN_GEOMETRY_H

static boolean coop_spawn_floor(real_point3d const *seed, real_point3d *floor)
{
    struct collision_result hit;
    real_point3d start=*seed;
    real_vector3d down;
    unsigned long flags=(_collision_test_for_player_teleport_flags &
        ~FLAG(_collision_test_ignore_invisible_surfaces_bit)) |
        FLAG(_collision_test_objects_bit) |
        FLAG(_collision_test_objects_machines_bit) | FLAG(_collision_test_objects_controls_bit);
    down.i=down.j=0.f;down.k=-0.8f;
    start.z+=0.3f;
    if(!collision_test_vector(flags,&start,&down,NONE,&hit) ||
        (hit.type!=_collision_result_structure && hit.type!=_collision_result_object) ||
        hit.plane.n.k<0.65f || hit.point.z>seed->z+0.3f || hit.point.z<seed->z-0.5f)
        return FALSE;
    *floor=hit.point;
    return TRUE;
}

static boolean coop_spawn_near(long anchor, struct player_starting_location *location)
{
    static real const directions[8][2]={
        {-1.f,0.f},{-0.70710677f,0.70710677f},{-0.70710677f,-0.70710677f},
        {0.f,1.f},{0.f,-1.f},{0.70710677f,0.70710677f},
        {0.70710677f,-0.70710677f},{1.f,0.f}};
    struct biped_datum *biped=biped_try_and_get(anchor);
    struct biped_definition *definition;
    struct object_datum *root;
    real_vector3d forward,left;
    real radius,height,distance;
    unsigned long geometry,body;
    int ring,index;
    if(!biped)return FALSE;
    definition=biped_definition_get(biped->definition_index);
    radius=definition->biped.collision_radius;
    height=definition->biped.collision_height_standing-2.f*radius;
    if(radius<=0.f||height<0.f)return FALSE;
    root=object_get(object_get_ultimate_parent(anchor));
    forward=root->object.forward;forward.k=0.f;
    if(normalize3d(&forward)==0.f){forward.i=1.f;forward.j=0.f;}
    left.i=-forward.j;left.j=forward.i;left.k=0.f;
    distance=MAX(2.f*radius+0.1f,root->object.bounding_sphere_radius+radius+0.15f);
    geometry=(_collision_test_for_player_teleport_flags &
        ~FLAG(_collision_test_ignore_invisible_surfaces_bit)) |
        FLAG(_collision_test_back_facing_surfaces_bit) |
        FLAG(_collision_test_objects_bit) |
        FLAG(_collision_test_objects_machines_bit) | FLAG(_collision_test_objects_controls_bit);
    body=geometry | FLAG(_collision_test_objects_bipeds_bit) | FLAG(_collision_test_objects_vehicles_bit);
    if(!network_coop_player_collisions())body|=FLAG(_collision_test_skip_player_bipeds_bit);
    for(ring=0;ring<2;ring++)for(index=0;index<8;index++){
        real_point3d seed=root->object.position,floor,base,from,to,checked;
        struct collision_result hit;
        struct location where;
        real reach=distance*(ring?1.5f:1.f);
        int sample;
        seed.x+=reach*(forward.i*directions[index][0]+left.i*directions[index][1]);
        seed.y+=reach*(forward.j*directions[index][0]+left.j*directions[index][1]);
        if(!coop_spawn_floor(&seed,&floor))continue;
        /* The whole footprint needs support; a center point can be at a cliff edge. */
        for(sample=0;sample<8;sample++){
            real_point3d edge=floor,support;
            edge.x+=1.1f*radius*directions[sample][0];
            edge.y+=1.1f*radius*directions[sample][1];
            if(!coop_spawn_floor(&edge,&support) || support.z<floor.z-0.15f || support.z>floor.z+0.15f)
                break;
        }
        if(sample<8)continue;
        from=root->object.position;from.z+=0.3f;
        to=floor;to.z+=0.3f;
        if(collision_test_line(geometry,&from,&to,NONE,&hit))continue;
        base=floor;base.z+=radius+0.03f;
        /* port: collision_test_pill checks BSP only. The zero-distance
         * fix query includes live objects and must never relocate the capsule. */
        if(!collision_fix_pill(body,&base,0.f,height,radius,NONE,&checked) ||
            checked.x!=base.x || checked.y!=base.y || checked.z!=base.z)continue;
        location->position=floor;
        location->position.z+=0.03f;
        /* port: object_new/biped_adjust_placement adds a centered pill's radius. */
        scenario_location_from_point(&where,&location->position);
        if(where.cluster_index==NONE || player_position_switches_bsp(&location->position))continue;
        location->facing=arctangent(forward.j,forward.i);
        return TRUE;
    }
    return FALSE;
}
#endif
