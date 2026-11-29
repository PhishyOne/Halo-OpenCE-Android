#ifndef BATTLE_ROYALE_DROP_H
#define BATTLE_ROYALE_DROP_H

/* Halo world units per 30 Hz tick. Applies only to the initial insertion.
   0.14 is 12.8 m/s downward; a full stick commands 50.3 m/s horizontally. */
#define BR_GLIDE_SPEED .55f
#define BR_GLIDE_SINK .14f
#define BR_DIVE_SINK .40f
#define BR_GLIDE_ACCEL .035f
#define BR_FLIGHT_ALTITUDE (500.f / 3.048f)

static __inline float br_drop_fall_velocity(float velocity, int dive)
{
	float change = -(dive ? BR_DIVE_SINK : BR_GLIDE_SINK) - velocity;
	if (change < -.012f) change = -.012f;
	if (change > .035f) change = .035f;
	return velocity + change;
}

static __inline float br_drop_reach(float height)
{
	/* Reserve the first acceleration and final braking distances. */
	return height * (BR_GLIDE_SPEED / BR_GLIDE_SINK) - 10.f;
}
#endif
