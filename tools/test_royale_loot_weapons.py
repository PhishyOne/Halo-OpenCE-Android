from pathlib import Path
import tempfile,subprocess
r=Path(__file__).resolve().parents[1];s=(r/'port/linux/game/battle_royale_map_loot.c').read_text();s=s[s.index('void platform_log'):]
prefix=r'''
#include "battle_royale_round.h"
#include <assert.h>
#include <string.h>
#include <stdarg.h>
#define NONE -1
#define TRUE 1
#define NUMBEROF(x) ((int)(sizeof(x)/sizeof((x)[0])))
#define TAG_BLOCK_GET_ELEMENT(b,i,t) (((t*)((b)->address))+(i))
#define SET_FLAG(f,b,v) ((f)|=1u<<(b))
#define _item_unclaimed_royale_loot_bit 0
typedef union {struct {float x,y,z;};float n[3];} real_point3d;
struct tag_block {int count;void *address;};
struct scenario_cutscene_flag {char name[32];real_point3d position;};
struct scenario_object_palette_entry {struct {long index;} reference;};
struct scenario {struct tag_block cutscene_flags,weapon_palette,equipment_palette;};
struct object_placement_data {long handle;real_point3d position;};
struct item_datum {struct {unsigned flags;} item;};
static struct item_datum item;
static unsigned rng=19;static int made;static struct object_placement_data created[256];
static unsigned local_random(void){rng=rng*1664525u+1013904223u;return rng>>16;}
static void object_placement_data_new(struct object_placement_data *p,long h,long a){(void)a;p->handle=h;}
static long object_new(struct object_placement_data *p){created[made++]=*p;return made;}
static struct item_datum *item_get(long h){(void)h;return &item;}
static void platform_log(const char *fmt,...){(void)fmt;}
'''
end=r'''
int main(void){
 struct scenario_cutscene_flag f[8]={0};
 struct scenario_object_palette_entry wp[3]={{{11}},{{-1}},{{22}}},ep[1]={{{99}}};
 struct scenario map={{8,f},{3,wp},{1,ep}};int seed,i,j;
 strcpy(f[0].name,"br_gun_land_00");strcpy(f[1].name,"br_gun_road_00");
 strcpy(f[2].name,"br_fixed_ammo");strcpy(f[3].name,"br_fixed_health");
 strcpy(f[4].name,"br_wild_00");strcpy(f[5].name,"br_wild_01");strcpy(f[6].name,"br_wild_02");strcpy(f[7].name,"br_wild_03");
 for(i=0;i<8;i++)f[i].position.x=(float)(i*5);
 for(seed=1;seed<100;seed++){
  rng=seed;made=0;battle_royale_populate_pickups(&map);assert(made==8);
  for(i=0;i<2;i++){
   for(j=0;j<made;j++)if(created[j].position.x==f[i].position.x)break;
   assert(j<made&&(created[j].handle==11||created[j].handle==22));
  }
 }
 return 0;
}
'''
def test_gun_markers_always_choose_weapons():
    with tempfile.TemporaryDirectory() as t:
     c=Path(t)/'loot.c';out=Path(t)/'loot';c.write_text(prefix+s+end)
     subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(r/'port/linux/game'),'-I'+str(r/'port/linux/include'),str(c),str(r/'port/linux/game/battle_royale_round.c'),'-lm','-o',str(out)],check=True);subprocess.run([str(out)],check=True)
    print('PASS 99 seeds: each gun marker is a real weapon despite mixed supplies and an invalid palette entry')

if __name__=='__main__':test_gun_markers_always_choose_weapons()
