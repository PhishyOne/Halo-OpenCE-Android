#ifndef HALO_VIP_H
#define HALO_VIP_H

enum { VIP_WINS = 3 };

struct game_engine;
union real_point3d;
boolean vip_enabled(void);
struct game_engine *vip_engine_get(struct game_engine const *slayer);
boolean vip_player_is_vip(long player_index);
boolean vip_unit_is_vip(long unit_index);
boolean vip_staging(void);
boolean vip_allow_passenger(long unit_index,long vehicle_index,short seat_index);
boolean vip_bot_goal(long player_index,union real_point3d *point);
boolean vip_bot_waiting(long player_index);
void vip_bot_sighting(long observer,long enemy,union real_point3d const *seen);
void vip_bot_hurt(long player);
boolean vip_bot_evading(long player);
void vip_format_title(long player_index,wchar_t *title);
long vip_write_network_state(byte *buffer,long size);
boolean vip_read_network_state(byte const *buffer,long size,boolean first);
#endif
