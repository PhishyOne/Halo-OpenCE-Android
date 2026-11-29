#ifndef BATTLE_ROYALE_ISLAND_H
#define BATTLE_ROYALE_ISLAND_H
#include "battle_royale_scatter.h"
#include "battle_royale_wire.h"

boolean battle_royale_island_active(void);
void battle_royale_island_reset(void);
void battle_royale_island_begin(const struct br_drop_route *route, const struct br_drop_pool *pool, uint32_t seed);
void battle_royale_island_landed(void);
void battle_royale_island_tick(void);
union real_point3d;
void battle_royale_island_draw_edge(const union real_point3d *eye);
boolean battle_royale_island_bot_goal(const union real_point3d *position, union real_point3d *goal);
boolean battle_royale_island_can_loot(const union real_point3d *position);
void battle_royale_island_send(void);
void battle_royale_island_receive(const struct distributed_royale_state *state);
union real_vector3d;
boolean battle_royale_camera_heading(union real_vector3d *heading);

#endif
