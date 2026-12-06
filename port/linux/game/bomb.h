#ifndef HALO_BOMB_H
#define HALO_BOMB_H
struct game_engine;
struct player_action;
union real_point3d;
boolean bomb_enabled(void);
boolean bomb_staging(void);
boolean bomb_out(long index);
boolean bomb_player_action(long index,struct player_action *action);
boolean bomb_weapon_is_bomb(long weapon_index);
boolean bomb_can_delete_skull(long weapon_index);
boolean bomb_bot_committed(long index);
boolean bomb_bot_goal(long index,union real_point3d *point);
struct game_engine *bomb_engine_get(struct game_engine const *slayer);
int bomb_hud_progress(long index);
void bomb_format_title(long index,wchar_t *title);
long bomb_write_network_state(byte *buffer,long size);
boolean bomb_read_network_state(byte const *buffer,long size,boolean first);
#endif
