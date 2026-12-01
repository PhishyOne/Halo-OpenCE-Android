#ifndef HALO_BOMB_POLICY_H
#define HALO_BOMB_POLICY_H
/* Reserve at least two bot guards, one at each site. */
static int bomb_patrol_count(int defenders)
{
    return defenders<3?0:defenders<6?1:2;
}
#include "network_bomb.h"
enum { BOMB_WAITING, BOMB_ACTIVE, BOMB_PLANTED, BOMB_INTERMISSION, BOMB_FINISHED };
enum { BOMB_NONE, BOMB_EXPLODED, BOMB_DEFUSED, BOMB_ATTACKERS_DEAD,
       BOMB_DEFENDERS_DEAD, BOMB_TIMEOUT, BOMB_ABORTED };
enum { BOMB_WINS=4, BOMB_ROUNDS=7, BOMB_ROUND_TICKS=3600, BOMB_FUSE_TICKS=1200,
       BOMB_PLANT_TICKS=150, BOMB_DEFUSE_TICKS=150, BOMB_STAGE_TICKS=90, BOMB_WAIT_TICKS=900 };
static int bomb_state_valid(struct distributed_bomb_state const *s,int game,int revision,int maximum)
{
    int total,i,j;
    if(s->game_number!=game || s->revision<revision || s->revision<0 ||
       s->phase<0 || s->phase>BOMB_FINISHED || s->round_index<0 || s->round_index>=BOMB_ROUNDS ||
       s->attack_team!=((game&1)^(s->round_index&1)) || s->phase_tick<0 || s->phase_tick>2592000 ||
       s->score[0]<0 || s->score[0]>BOMB_WINS || s->score[1]<0 || s->score[1]>BOMB_WINS ||
       s->reason<0 || s->reason>BOMB_ABORTED || s->carrier_slot < -1 || s->carrier_slot>=maximum ||
       (s->carrier_slot==-1)!=(s->carrier_identity==0) ||
       s->actor_slot < -1 || s->actor_slot>=maximum || s->progress<0 ||
       s->progress>(s->phase==BOMB_PLANTED?BOMB_DEFUSE_TICKS:BOMB_PLANT_TICKS) ||
       (s->actor_slot==-1 && s->progress!=0))return 0;
    if(!(s->position[0]>=-100000 && s->position[0]<=100000 &&
         s->position[1]>=-100000 && s->position[1]<=100000 &&
         s->position[2]>=-100000 && s->position[2]<=100000))return 0;
    if((s->site_count!=0 && s->site_count!=2) || s->planted_site < -1 || s->planted_site>1)return 0;
    for(i=0;i<2;i++)for(j=0;j<3;j++)
        if(!(s->sites[i][j]>=-100000 && s->sites[i][j]<=100000) ||
           (!s->site_count && s->sites[i][j]!=0))return 0;
    if(s->site_count==2) {
        float x=s->sites[0][0]-s->sites[1][0],y=s->sites[0][1]-s->sites[1][1];
        if(!(x*x+y*y>=36.0f))return 0;
    }
    if((s->phase==BOMB_ACTIVE || s->phase==BOMB_PLANTED) && s->site_count!=2)return 0;
    if(s->phase==BOMB_PLANTED) {
        if(s->planted_site<0)return 0;
        for(j=0;j<3;j++)if(s->position[j]!=s->sites[s->planted_site][j])return 0;
    } else if((s->phase==BOMB_ACTIVE || s->phase==BOMB_WAITING) && s->planted_site!=-1)return 0;
    if(s->planted_site!=-1 && s->site_count!=2)return 0;
    if(s->phase==BOMB_ACTIVE && s->actor_slot!=-1 && s->actor_slot!=s->carrier_slot)return 0;
    total=s->score[0]+s->score[1];
    if(s->phase==BOMB_FINISHED){
        if(s->carrier_slot!=-1 || s->actor_slot!=-1)return 0;
        if(s->reason==BOMB_ABORTED)return total==s->round_index;
        return total==s->round_index+1 && (s->score[0]==BOMB_WINS || s->score[1]==BOMB_WINS) &&
            s->reason>=BOMB_EXPLODED && s->reason<=BOMB_TIMEOUT;
    }
    if(s->score[0]==BOMB_WINS || s->score[1]==BOMB_WINS)return 0;
    if(s->phase==BOMB_INTERMISSION)
        return total==s->round_index+1 && s->round_index<BOMB_ROUNDS-1 &&
            s->reason>=BOMB_EXPLODED && s->reason<=BOMB_TIMEOUT &&
            s->carrier_slot==-1 && s->actor_slot==-1;
    if(total!=s->round_index || s->reason!=BOMB_NONE)return 0;
    if(s->phase==BOMB_WAITING)return s->carrier_slot==-1 && s->actor_slot==-1;
    return s->phase!=BOMB_PLANTED || s->carrier_slot==-1;
}
static int bomb_outcome(int planted,int attackers,int defenders,int elapsed,int defused)
{
    if(planted){
        /* A fuse expiring on the completion tick wins over a late defuse. */
        if(elapsed>=BOMB_FUSE_TICKS)return BOMB_EXPLODED;
        if(defused)return BOMB_DEFUSED;
        if(!defenders)return BOMB_DEFENDERS_DEAD;
        return BOMB_NONE;
    }
    if(!attackers)return BOMB_ATTACKERS_DEAD;
    if(!defenders)return BOMB_DEFENDERS_DEAD;
    if(elapsed>=BOMB_ROUND_TICKS)return BOMB_TIMEOUT;
    return BOMB_NONE;
}
static int bomb_end_round(struct distributed_bomb_state *s,int tick,int reason)
{
    int winner;
    if((s->phase!=BOMB_ACTIVE && s->phase!=BOMB_PLANTED) ||
       reason<BOMB_EXPLODED || reason>BOMB_TIMEOUT)return 0;
    winner=reason==BOMB_EXPLODED || reason==BOMB_DEFENDERS_DEAD?s->attack_team:1-s->attack_team;
    s->score[winner]++;
    s->phase=s->score[winner]==BOMB_WINS?BOMB_FINISHED:BOMB_INTERMISSION;
    s->phase_tick=tick;s->reason=reason;s->carrier_slot=-1;s->carrier_identity=0;
    s->actor_slot=-1;s->progress=0;s->revision++;
    return 1;
}
#endif
