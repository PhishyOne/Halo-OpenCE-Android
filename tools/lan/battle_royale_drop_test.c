#include "battle_royale_drop.h"
#include "battle_royale_wire.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

static int descent(float metres,int dive)
{
	float height=metres/3.048f,velocity=-.08f;
	int ticks=0;
	while(height>0 && ticks<10000) {
		velocity=br_drop_fall_velocity(velocity-.0035f,dive);
		assert(velocity<0 && velocity>=-BR_DIVE_SINK-.00001f);
		height+=velocity;++ticks;
	}
	assert(ticks<10000);
	return ticks;
}
int main(void)
{
	struct distributed_royale_state s={0},bad;
	int glide=descent(500,0),dive=descent(500,1),high=descent(322,0),old=descent(290,0),i;
	float velocity=-.4f;
	assert(glide>1100 && glide<1250 && dive<glide/2);
	assert(high>700 && high<820 && old>600);
	for(i=0;i<20;i++)velocity=br_drop_fall_velocity(velocity-.0035f,0);
	assert(fabsf(velocity+BR_GLIDE_SINK)<.0001f);
	assert(br_drop_reach(500/3.048f)*3.048f>1850);
	s.route=(struct br_drop_route){{-1200,-400,160},{1200,400,160},
		{-1312,-1312,-2},{1312,1312,296},.9486833f,.3162278f};
	s.finish=(struct battle_royale_point){100,200,0};s.generation=9;s.flags=7;s.elapsed=300;
	assert(distributed_royale_state_valid(&s,9));assert(!distributed_royale_state_valid(&s,8));
	bad=s;bad.flags|=16;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.elapsed=-1;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.finish.x=NAN;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.route.start.z=INFINITY;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.route.forward_x=5;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.route.upper.x=bad.route.lower.x;assert(!distributed_royale_state_valid(&bad,9));
	bad=s;bad.finish.y=20000;assert(!distributed_royale_state_valid(&bad,9));
	printf("Suit drop: %.1f s glide, %.1f s dive, %.1f s above high ground; validated 80-byte host state.\n",
		glide/30.f,dive/30.f,high/30.f);
	return 0;
}
