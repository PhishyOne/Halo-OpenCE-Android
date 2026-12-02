"""Exercise the production storm damage policy with native engine-call stand-ins."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class StormTest(unittest.TestCase):
    def test_exposure_grace_and_damage(self):
        source=(ROOT/'port/linux/game/battle_royale_island.c').read_text()
        damage=source[source.index('static void storm_damage_players(void)'):source.index('#ifdef HALO_ANDROID\nstatic void publish_map')]
        prefix=r'''
#include <assert.h>
#include <stdarg.h>
#include <string.h>
#define NONE -1
#define HALO_PORT_MAXIMUM_NETWORK_PLAYERS 128
#define DATUM_INDEX_TO_ABSOLUTE_INDEX(x) (x)
#define TEST_FLAG(flags,bit) ((flags)&(1u<<(bit)))
#define _object_dead_bit 0
typedef float real;
typedef struct {float x,y,z;} real_point3d;
struct data_iterator {int datum_index,done;};
struct player_datum {long unit_index;int quit_out_of_game;};
struct unit_datum {struct {unsigned damage_flags;float body_vitality,shield_vitality;} object;};
struct damage_definition {float damage_lower_bound,damage_upper_bound;};
struct damage_effect_definition {struct damage_definition damage;};
struct damage_data {float multiplier;real_point3d origin,epicenter;};
struct circle {float x,y,radius;};
static struct {long damage_tag;int outside_seconds[128];long exposed_unit[128];
 struct {int stage,damage;struct circle current;} storm;int trace,elapsed;} island;
static struct player_datum player;static struct unit_datum unit;
static struct damage_effect_definition effect={{155,155}};
static real_point3d position;static int hits;static float dealt;
static int player_data;
static void data_iterator_new(struct data_iterator *it,int unused){(void)unused;it->done=0;it->datum_index=0;}
static struct player_datum *data_iterator_next(struct data_iterator *it){return it->done++?0:&player;}
static struct unit_datum *unit_try_and_get(long id){return id==NONE?0:&unit;}
static struct damage_effect_definition *damage_effect_definition_get(long id){(void)id;return &effect;}
static void object_get_origin(long id,real_point3d *p){(void)id;*p=position;}
static int battle_royale_outside(struct circle *c,float x,float y){return (x-c->x)*(x-c->x)+(y-c->y)*(y-c->y)>c->radius*c->radius;}
static void damage_data_new(struct damage_data *d,long id){(void)id;memset(d,0,sizeof(*d));}
static void object_cause_damage(struct damage_data *d,long id,int a,int b,int c,void *n){
 (void)id;(void)a;(void)b;(void)c;(void)n;++hits;dealt+=d->multiplier*155;
}
static void platform_log(char const *fmt,...){(void)fmt;}
'''
        tests=r'''
int main(void){
 int i;island.damage_tag=1;island.storm.current.radius=10;island.storm.stage=1;
 island.storm.damage=1;player.unit_index=77;position.x=20;
 for(i=0;i<8;i++){storm_damage_players();}assert(hits==0);
 storm_damage_players();assert(hits==1&&dealt>.999f&&dealt<1.001f);
 position.x=0;storm_damage_players();assert(island.outside_seconds[0]==0);
 position.x=20;for(i=0;i<8;i++)storm_damage_players();assert(hits==1);
 player.unit_index=78;storm_damage_players();assert(hits==1&&island.outside_seconds[0]==1);
 memset(island.outside_seconds,0,sizeof(island.outside_seconds));
 island.storm.stage=3;island.storm.damage=2;
 for(i=0;i<3;i++){storm_damage_players();}assert(hits==1);
 storm_damage_players();assert(hits==2&&dealt>2.999f&&dealt<3.001f);
 unit.object.damage_flags=1;storm_damage_players();assert(hits==2);
 unit.object.damage_flags=0;player.quit_out_of_game=1;storm_damage_players();assert(hits==2);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as folder:
            c=Path(folder)/'storm.c';exe=Path(folder)/'storm';c.write_text(prefix+damage+tests)
            subprocess.run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror',str(c),'-o',str(exe)],check=True)
            subprocess.run([exe],check=True)



if __name__=='__main__':unittest.main()
