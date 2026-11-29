#ifndef BATTLE_ROYALE_FLIGHT_H
#define BATTLE_ROYALE_FLIGHT_H

boolean battle_royale_island_map(void);
void battle_royale_flight_reset(void);
void battle_royale_flight_tick(void);
union real_vector2d;
boolean battle_royale_guided_velocity(long biped_index, union real_vector2d *desired);
boolean battle_royale_drop_vertical(long biped_index, float *velocity);
int battle_royale_rider_state(long player_index);
void battle_royale_client_rider(long player_index, long biped_index, int state);
struct player_action;
void battle_royale_cabin_controls(long player, struct player_action *action);

struct observer_command;
boolean battle_royale_insertion_camera(short local_player_index, struct observer_command *command);

#endif
