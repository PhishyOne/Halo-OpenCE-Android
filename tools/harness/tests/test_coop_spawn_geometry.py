"""Real spawn selector with analytic floors, tunnel ceilings and cliff edges."""
import pytest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build,read,run,function,mutated,CHECK_FAILED

def generated(fault=False):
    code=function(read('source/game/players.c'),'players_coop_spawn_location')
    if fault:
        code=mutated(code,'if(coop_spawn_near(players_coop_spawn_beside_index,location))return location;',
            'location->position=object_get(players_coop_spawn_beside_index)->object.position; location->position.x-=.8f; return location;')
    return (('spawn.inc',code),('coop_spawn_geometry.h',read('port/linux/game/coop_spawn_geometry.h')),
        ('first_spawn.inc',function(read('source/game/players.c'),'players_coop_spawn_first')))

@pytest.mark.parametrize('case',['flat','cliff','footprint','wall','tunnel','tunnel-fit','void',
    'drop','upper','slope','bsp','loading','vehicle','elevator','occupied','occupied-off','first'])
def test_supported_spawn(case):
    status,output=run(build('coop_spawn_geometry',generated()),case)
    assert status==0,output

def test_unsupported_fallback_rejected():
    status,output=run(build('coop_spawn_geometry',generated(True)),'cliff')
    assert status==CHECK_FAILED,output
