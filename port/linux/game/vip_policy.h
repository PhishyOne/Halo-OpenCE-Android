#ifndef HALO_VIP_POLICY_H
#define HALO_VIP_POLICY_H
#include "network_vip.h"

enum { VIP_WAITING, VIP_ACTIVE, VIP_INTERMISSION, VIP_FINISHED };
enum { VIP_NONE, VIP_EXTRACTED, VIP_LOST, VIP_TIMEOUT, VIP_DEFENDERS_LEFT, VIP_ABORTED };
#include "vip.h"
enum { VIP_ROUND_TICKS=5400, VIP_STAGE_TICKS=90, VIP_WAIT_LIMIT=900 };

/* The same policy is used by the game and the native fixture. The VIP's
 * death takes precedence over extraction on the same simulation tick. */
static int vip_round_outcome(int living, int arrived, int defenders, int elapsed)
{
    if (!living) return VIP_LOST;
    if (arrived) return VIP_EXTRACTED;
    if (!defenders) return VIP_DEFENDERS_LEFT;
    if (elapsed >= VIP_ROUND_TICKS) return VIP_TIMEOUT;
    return VIP_NONE;
}

static int vip_state_valid(const struct distributed_vip_state *s, int game,
                           int minimum_revision, int maximum_players)
{
    int first_team, opportunities[2], clinched;
    if (s->game_number!=game || s->revision<minimum_revision || s->revision<0 ||
        s->phase<VIP_WAITING || s->phase>VIP_FINISHED ||
        s->round_index<0 || s->round_index>=VIP_ROUNDS || s->escort_team<0 || s->escort_team>1 ||
        s->escort_team!=((game+s->round_index)&1) ||
        s->phase_tick<0 || s->phase_tick>2592000 ||
        s->score[0]<0 || s->score[0]>VIP_WINS || s->score[1]<0 || s->score[1]>VIP_WINS ||
        s->reason<VIP_NONE || s->reason>VIP_ABORTED) return 0;
    first_team=game&1;
    opportunities[first_team]=(s->round_index+1)/2;
    opportunities[1-first_team]=s->round_index/2;
    /* Prior outcomes are unknown here. The current resolved attempt can
     * increase its team's score only when the host reports an extraction. */
    if ((s->phase==VIP_INTERMISSION || s->phase==VIP_FINISHED) && s->reason==VIP_EXTRACTED)
        opportunities[s->escort_team]++;
    if (s->score[0]>opportunities[0] || s->score[1]>opportunities[1]) return 0;
    clinched=s->score[0]==VIP_WINS || s->score[1]==VIP_WINS;
    if (clinched && s->phase!=VIP_FINISHED) return 0;
    if (s->phase==VIP_ACTIVE)
        return s->vip_slot>=0 && s->vip_slot<maximum_players && s->vip_identity!=0 &&
            s->reason==VIP_NONE;
    if (s->vip_slot!=-1 || s->vip_identity!=0) return 0;
    if (s->phase==VIP_WAITING) return s->reason==VIP_NONE;
    if (s->reason==VIP_EXTRACTED && s->score[s->escort_team]==0) return 0;
    if (s->phase==VIP_INTERMISSION)
        return s->round_index<VIP_ROUNDS-1 && s->reason>=VIP_EXTRACTED && s->reason<=VIP_DEFENDERS_LEFT;
    return s->reason==VIP_ABORTED ? !clinched :
        (clinched || s->round_index==VIP_ROUNDS-1) &&
        s->reason>=VIP_EXTRACTED && s->reason<=VIP_DEFENDERS_LEFT;
}

static int vip_start_round(struct distributed_vip_state *s, int tick, int slot, uint32_t identity)
{
    if (s->phase!=VIP_WAITING || slot<0 || !identity) return 0;
    s->phase=VIP_ACTIVE; s->phase_tick=tick; s->vip_slot=slot; s->vip_identity=identity;
    s->reason=VIP_NONE; s->revision++;
    return 1;
}

static int vip_end_round(struct distributed_vip_state *s,int tick,int reason)
{
    if(s->phase!=VIP_ACTIVE || reason<VIP_EXTRACTED || reason>VIP_DEFENDERS_LEFT) return 0;
    if(reason==VIP_EXTRACTED) s->score[s->escort_team]++;
    s->phase=s->round_index==VIP_ROUNDS-1 || s->score[s->escort_team]==VIP_WINS ?
        VIP_FINISHED : VIP_INTERMISSION;
    s->reason=reason; s->phase_tick=tick; s->vip_slot=-1; s->vip_identity=0; s->revision++;
    return 1;
}

static int vip_next_round(struct distributed_vip_state *s,int tick)
{
    if(s->phase!=VIP_INTERMISSION||s->round_index>=VIP_ROUNDS-1) return 0;
    s->round_index++; s->escort_team=1-s->escort_team; s->phase=VIP_WAITING;
    s->phase_tick=tick; s->reason=VIP_NONE; s->revision++;
    return 1;
}

static void vip_abort(struct distributed_vip_state *s,int tick)
{
    if(s->phase==VIP_FINISHED) return;
    s->phase=VIP_FINISHED;s->phase_tick=tick;s->vip_slot=-1;s->vip_identity=0;
    s->reason=VIP_ABORTED;s->revision++;
}
#endif
