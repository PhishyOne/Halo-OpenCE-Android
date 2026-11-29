#ifndef BATTLE_ROYALE_WIRE_H
#define BATTLE_ROYALE_WIRE_H
#include "battle_royale_scatter.h"

enum { BR_NET_ACTIVE=1, BR_NET_LANDED=2, BR_NET_ELIMINATION=4, BR_NET_HIGHLANDS=8 };
struct distributed_royale_state {
	struct br_drop_route route;
	struct battle_royale_point finish;
	int32_t elapsed, generation;
	uint32_t flags;
};
typedef char verify_distributed_royale_state_size[sizeof(struct distributed_royale_state)==80?1:-1];

static __inline int distributed_royale_state_valid(const struct distributed_royale_state *s, int generation)
{
	const struct br_drop_route *r=&s->route;
	float values[17]={r->start.x,r->start.y,r->start.z,r->end.x,r->end.y,r->end.z,
		r->lower.x,r->lower.y,r->lower.z,r->upper.x,r->upper.y,r->upper.z,
		r->forward_x,r->forward_y,s->finish.x,s->finish.y,s->finish.z};
	float heading=r->forward_x*r->forward_x+r->forward_y*r->forward_y;
	int i;
	if (s->generation!=generation || s->elapsed<0 || s->elapsed>2000000000 ||
		!(s->flags&BR_NET_ACTIVE) || (s->flags&~15u)) return 0;
	for(i=0;i<17;i++)if(!(values[i]>=-32768.f && values[i]<=32768.f))return 0;
	return r->upper.x>r->lower.x && r->upper.y>r->lower.y && r->upper.z>r->lower.z &&
		heading>.99f && heading<1.01f &&
		r->start.x>=r->lower.x && r->start.x<=r->upper.x && r->end.x>=r->lower.x && r->end.x<=r->upper.x &&
		r->start.y>=r->lower.y && r->start.y<=r->upper.y && r->end.y>=r->lower.y && r->end.y<=r->upper.y &&
		r->start.z>=r->lower.z && r->start.z<=r->upper.z && r->end.z>=r->lower.z && r->end.z<=r->upper.z &&
		s->finish.x>=r->lower.x && s->finish.x<=r->upper.x &&
		s->finish.y>=r->lower.y && s->finish.y<=r->upper.y &&
		s->finish.z>=r->lower.z && s->finish.z<=r->upper.z;
}
#endif
