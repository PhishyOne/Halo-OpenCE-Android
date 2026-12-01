"""Actual Bomb Run game engine and state policy, fake world and integration guards."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest
from tools.harness import function

ROOT=Path(__file__).resolve().parents[1]
GAME=ROOT/"port/linux/game"

class BombTests(unittest.TestCase):
    def test_real_weapon_cycle_preserves_guns_and_selects_third_slot(self):
        weapons=(ROOT/'source/items/weapons.c').read_text()
        units=(ROOT/'source/units/units.c').read_text()
        code=r'''
#include <assert.h>
typedef int boolean;
#define NONE (-1)
#define FALSE 0
#define MAXIMUM_WEAPONS_PER_UNIT 4
static int bomb;
struct weapon_datum {int definition_index;};
struct weapon_definition {struct {unsigned flags;} weapon;};
struct unit_datum {struct {long weapon_object_indices[4],weapon_last_used_at_game_time[4];} unit;};
static struct weapon_datum weapons[4]={{0},{1},{2},{3}};
static struct weapon_definition defs[4]={{{0}},{{0}},{{0}},{{8}}};
static struct unit_datum unit={{{1,2,3,NONE},{0,0,0,0}}};
static struct weapon_datum *weapon_get(long i){assert(i>=0&&i<4);return &weapons[i];}
static struct weapon_definition *weapon_definition_get(int i){return &defs[i];}
static boolean bomb_weapon_is_bomb(long i){return bomb&&i==3;}
static struct unit_datum *unit_get(long i){assert(i==0);return &unit;}
static int unit_can_use_weapon(long u,long w){(void)u;return w!=NONE;}
#define match_assert(file,line,test) assert(test)
MUST_READY
NEXT_WEAPON
int main(void){
 bomb=1;
 assert(!weapon_must_be_readied(3));
 assert(unit_weapon_next_index(0,0,1)==1);
 assert(unit_weapon_next_index(0,1,1)==2);
 assert(unit_weapon_next_index(0,2,1)==0);
 assert(unit.unit.weapon_object_indices[0]==1&&unit.unit.weapon_object_indices[1]==2);
 unit.unit.weapon_object_indices[2]=NONE;
 assert(unit_weapon_next_index(0,1,1)==0);
 unit.unit.weapon_object_indices[2]=3;bomb=0;
 assert(weapon_must_be_readied(3));
 assert(unit_weapon_next_index(0,2,1)==2); /* ordinary Oddball stays forced */
 return 0;
}
'''.replace('MUST_READY',function(weapons,'weapon_must_be_readied')).replace(
            'NEXT_WEAPON',function(units,'unit_weapon_next_index'))
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory);(work/'test.c').write_text(code)
            built=subprocess.run([os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Wextra','-Werror',
                            str(work/'test.c'),'-o',str(work/'test')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            subprocess.run([str(work/'test')],check=True,capture_output=True,text=True)

    def test_native_engine_and_wire(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            src=(GAME/"bomb.c").read_text()
            src=re.sub(r'^#include .*$', '',src,flags=re.M)
            (work/"bomb_impl.inc").write_text(src)
            cmd=[os.environ.get("CC","cc"),"-std=gnu99","-Wall","-Wextra","-Werror",
                 "-Wno-unused-function","-I",str(work),"-I",str(GAME),
                 str(ROOT/"tools/harness/tests/bomb.c"),"-o",str(work/"bomb-test"),"-lm"]
            built=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run([str(work/"bomb-test")],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            print(run.stdout.strip())

    def test_production_geometry_helpers(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            src=(GAME/"bots.c").read_text()
            (work/"bomb_routes.inc").write_text("\n".join(function(src,name) for name in
                ("bots_objective_route","bots_objective_cover","bots_objective_patrol")))
            cmd=[os.environ.get("CC","cc"),"-std=gnu99","-Wall","-Wextra","-Werror",
                 "-I",str(work),str(ROOT/"tools/harness/tests/bomb_routes.c"),"-lm","-o",str(work/"test")]
            built=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run([str(work/"test")],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            print(run.stdout.strip())


if __name__=="__main__": unittest.main()
