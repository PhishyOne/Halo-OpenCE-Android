#include "battle_royale_storm.h"
#include <math.h>

struct storm_stage { float radius_fraction; int hold, close; float damage, edge_speed; };
/* Seconds of looting/relocation, seconds of movement, raw environmental damage per second.
   The final clearing is chosen from the loaded scenario. Interpolating all centres toward it
   keeps every target contained in the previous circle, including between simulation ticks. */
static const struct storm_stage stages[] = {
	{.80f, 150, 90, .25f, 1.5f}, {.55f, 90, 90, .5f, 1.6f}, {.28f, 75, 75, 1.5f, 1.75f},
	{.10f, 60, 60, 4.f, 1.85f}, {.025f, 45, 45, 9.f, 1.9f}, {0.f, 20, 30, 18.f, 1.9f}
};

void br_storm_sample(const struct battle_royale_circle *island, const struct battle_royale_point *finish,
	int elapsed_ticks, struct br_storm_view *view)
{
	struct battle_royale_circle start = *island;
	int i;
	for (i = 0; i < (int)(sizeof(stages)/sizeof(stages[0])); ++i) {
		const struct storm_stage *s = &stages[i];
		struct battle_royale_zone zone;
		int close_ticks, close_end;
		float dx, dy, travel;
		zone.start = start;
		zone.end.x = finish->x + (island->x - finish->x) * s->radius_fraction;
		zone.end.y = finish->y + (island->y - finish->y) * s->radius_fraction;
		zone.end.radius = island->radius * s->radius_fraction;
		/* Limit the fastest side, including centre drift. The old fixed
		   150-second first close swept the 8 km map faster than foot travel. */
		dx=zone.end.x-start.x; dy=zone.end.y-start.y;
		travel=start.radius-zone.end.radius+(float)sqrt(dx*dx+dy*dy);
		close_ticks=(int)(travel*30.f/s->edge_speed)+1;
		if(close_ticks<s->close*30)close_ticks=s->close*30;
		close_end=s->hold*30+close_ticks;
		zone.hold_ticks = s->hold * 30;
		zone.close_ticks = close_ticks;
		zone.damage_interval_ticks = 30;
		view->next = zone.end;
		view->stage = i + 1;
		view->damage = s->damage;
		if (elapsed_ticks < close_end) {
			int holding = elapsed_ticks < zone.hold_ticks;
			view->state = holding ? BR_HOLDING : BR_CLOSING;
			view->seconds_left = ((holding ? zone.hold_ticks : close_end) - elapsed_ticks + 29) / 30;
			view->current = battle_royale_circle_at(&zone, elapsed_ticks);
			return;
		}
		start = zone.end;
		elapsed_ticks -= close_end;
	}
	view->state = BR_FINAL;
	view->seconds_left = 0;
	view->current = view->next;
}
