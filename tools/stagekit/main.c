/*
MAIN.C

StageKit (README.md): writes a scenario's map, in code.

usage: stagekit --list
       stagekit <scenario> <map file>
*/

/* ---------- headers */

#include "stagekit.h"

/* ---------- globals */

extern struct stagekit_scenario const scenario_walk;
extern struct stagekit_scenario const scenario_obstacle;
extern struct stagekit_scenario const scenario_elevator;

extern struct stagekit_scenario const scenario_royale_footprint;

extern struct stagekit_scenario const scenario_royale_crossroads;

static struct stagekit_scenario const *const scenarios[] = { &scenario_walk, &scenario_obstacle, &scenario_elevator,
	&scenario_royale_footprint, &scenario_royale_crossroads };

/* ---------- public code */

static void multiplayer_starts(struct stage *stage)
{
	struct scenario_cutscene_flag *flags = stage->scenario->cutscene_flags.address;
	struct player_starting_location *old = stage->scenario->players.address;
	struct player_starting_location *starts;
	real_point3d fallback = old->position;
	long i, cell, count = 0, next = 0;

	for (i = 0; i < stage->scenario->cutscene_flags.count; ++i)
		if (!strncmp(flags[i].name, "br_land_", 8)) ++count;
	starts = cache_block(&stage->scenario->players, 4 * (count ? count : 1), sizeof(*starts));
	for (i = 0; i < (count ? stage->scenario->cutscene_flags.count : 1); ++i)
	{
		if (count && strncmp(flags[i].name, "br_land_", 8)) continue;
		for (cell = 0; cell < 4; ++cell, ++next)
		{
			starts[next].position = count ? flags[i].position : fallback;
			starts[next].position.x += (cell % 2 - .5f) * .75f;
			starts[next].position.y += (cell / 2 - .5f) * .75f;
			starts[next].position.z += .1f;
			starts[next].team_index = cell % 2;
			starts[next].structure_bsp_reference_index = 0;
			starts[next].game_types[0] = 12; /* game_engine.c: _game_engine_all */
		}
	}
}

int main(
	int argc,
	char **argv)
{
	struct stage stage = { 0 };
	struct stagekit_scenario const *scenario = NULL;
	long tag_count;
	unsigned long index;

	if (argc == 2 && !strcmp(argv[1], "--list"))
	{
		for (index = 0; index < NUMBEROF(scenarios); index++)
			printf("%-12s %s\n", scenarios[index]->name, scenarios[index]->description);
		return 0;
	}
	for (index = 0; (argc == 3 || (argc == 4 && !strcmp(argv[3], "--multiplayer"))) && index < NUMBEROF(scenarios); index++)
	{
		if (!strcmp(scenarios[index]->name, argv[1]))
			scenario = scenarios[index];
	}
	if (!scenario)
	{
		fprintf(stderr, "usage: stagekit --list\n       stagekit <scenario> <map file>\n");
		return 2;
	}
	stage_build(&stage, scenario);
	if (argc == 4)
	{
		stage.scenario->type = _scenario_type_multiplayer;
		multiplayer_starts(&stage);
	}
	cache_write(argv[2], &tag_count, stage.scenario->type);
	printf("stagekit: %s: %s, %ld tags\n", scenario->name, argv[2], tag_count);
	return 0;
}
