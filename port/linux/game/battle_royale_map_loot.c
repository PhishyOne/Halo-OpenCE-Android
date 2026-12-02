/* Read only the map's loot flags. Other named points remain available to scripts. */
#include "cseries.h"
#include "math/real_math.h"
#include "items/items.h"
#include "scenario/scenario.h"
#include "scenario/scenario_definitions.h"
#include "battle_royale_round.h"

void platform_log(char const *format, ...);

static int placing_royale_loot;
int battle_royale_placing_pickups(void) { return placing_royale_loot; }

int battle_royale_seed_scenario_loot(struct battle_royale_round *round, const struct scenario *scenario,
	const uint32_t *weapons, int weapon_count, uint32_t seed)
{
	struct battle_royale_loot_marker markers[BR_MAX_LOOT];
	int count = 0;
	long i;
	if (!scenario) return 0;
	for (i=0; i<scenario->cutscene_flags.count; ++i) {
		const struct scenario_cutscene_flag *flag = TAG_BLOCK_GET_ELEMENT(
			&scenario->cutscene_flags,i,struct scenario_cutscene_flag);
		if (strncmp(flag->name,"br_in_",6) && strncmp(flag->name,"br_fixed_",9) &&
			strncmp(flag->name,"br_wild_",8) && strncmp(flag->name,"br_gun_",7)) continue;
		if (count == BR_MAX_LOOT) return 0;
		memcpy(markers[count].name,flag->name,sizeof(markers[count].name));
		markers[count].point.x = flag->position.x;
		markers[count].point.y = flag->position.y;
		markers[count].point.z = flag->position.z;
		++count;
	}
	return battle_royale_place_marked_loot(round,markers,count,weapons,weapon_count,3,4,seed);
}


/* The authored scenario palette owns the set of stock pickups and their dependencies.
   Sampling is host-only. Native objects provide normal inventory, gravity and LAN state. */
void battle_royale_populate_pickups(struct scenario const *map)
{
    static struct battle_royale_round selection;
    struct tag_block const *palettes[] = {&map->weapon_palette, &map->equipment_palette};
    uint32_t items[BR_MAX_LOOT], seed;
    int count = 0, gun_count = 0, p, i, spawned = 0, guns = 0;
    for (p=0; p<NUMBEROF(palettes); ++p) {
        struct scenario_object_palette_entry const *entries = palettes[p]->address;
        for (i=0; i<palettes[p]->count && count<BR_MAX_LOOT; ++i) {
            long handle = entries[i].reference.index;
            if (handle != NONE && handle != 0) {
                items[count++] = (uint32_t)handle;
                if (p==0) ++gun_count;
            }
        }
    }
    if (!count) return;
    seed = (uint32_t)local_random() << 16;
    seed |= local_random();
    memset(&selection, 0, sizeof(selection));
    selection.phase = BR_PLAYING;
    selection.last_tick = -1;
    if (!battle_royale_seed_scenario_loot(&selection, map, items, count, seed)) return;
    /* Dedicated gun markers always choose the weapon palette, independent
       of the general pool of ammunition, health packs and grenades. */
    for (i=0; i<selection.loot_count && gun_count>0; ++i) {
        long j;
        for (j=0; j<map->cutscene_flags.count; ++j) {
            const struct scenario_cutscene_flag *flag = TAG_BLOCK_GET_ELEMENT(
                &map->cutscene_flags,j,struct scenario_cutscene_flag);
            if (!strncmp(flag->name,"br_gun_",7) &&
                flag->position.x == selection.loot[i].position.x &&
                flag->position.y == selection.loot[i].position.y &&
                flag->position.z == selection.loot[i].position.z) {
                selection.loot[i].weapon=items[battle_royale_random(&seed) % gun_count];
                break;
            }
        }
    }
    placing_royale_loot = 1;
    for (i=0; i<selection.loot_count; ++i) {
        struct battle_royale_pickup const *pickup = &selection.loot[i];
        struct object_placement_data placement;
        long object_index;
        object_placement_data_new(&placement, (long)pickup->weapon, NONE);
        placement.position = (real_point3d){{pickup->position.x, pickup->position.y, pickup->position.z+.035f}};
        object_index = object_new(&placement);
        if (object_index != NONE) {
            struct item_datum *item = item_get(object_index);
            SET_FLAG(item->item.flags, _item_unclaimed_royale_loot_bit, TRUE);
            ++spawned;
            for (p=0; p<gun_count; ++p) if (items[p]==pickup->weapon) { ++guns; break; }
        }
    }
    placing_royale_loot = 0;
    platform_log("Halo Royale: spawned %d of %d native pickups (%d weapons)", spawned, selection.loot_count, guns);
}
