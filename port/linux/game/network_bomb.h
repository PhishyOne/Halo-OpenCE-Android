#ifndef HALO_NETWORK_BOMB_H
#define HALO_NETWORK_BOMB_H
#include <stdint.h>
/* Host-owned objective state. World coordinates use the engine's float ABI. */
struct distributed_bomb_state {
    int32_t game_number, revision, phase, round_index, attack_team, phase_tick;
    int32_t carrier_slot;
    uint32_t carrier_identity;
    int32_t score[2], reason;
    float position[3];
    int32_t actor_slot, progress;
    float sites[2][3];
    int32_t site_count, planted_site;
};
typedef char verify_distributed_bomb_state_size[sizeof(struct distributed_bomb_state)==96?1:-1];
#endif
