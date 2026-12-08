"""Real co-op selector, real BSP-only pill query and object-aware zero-distance fix."""
import pytest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build,read,run,function,mutated,CHECK_FAILED

CASES=['flat','cliff','footprint','wall','tunnel','tunnel-fit','void',
    'drop','upper','slope','bsp','loading','vehicle','elevator','occupied',
    'occupied-off','first','centered','vehicle-overlap','scenery-overlap','moving-lift','api-contract']

def generated(fault=None):
    code=function(read('source/game/players.c'),'players_coop_spawn_location')
    header=read('port/linux/game/coop_spawn_geometry.h')
    if fault=='fallback':
        code=mutated(code,'if(coop_spawn_near(players_coop_spawn_beside_index,location))return location;',
            'location->position=object_get(players_coop_spawn_beside_index)->object.position; location->position.x-=.8f; return location;')
    if fault=='bsp-only':
        header=mutated(header,'collision_fix_pill(body,&base,0.f,height,radius,NONE,&checked)',
            'legacy_fix_pill(body,&base,0.f,height,radius,NONE,&checked)')
    if fault=='master-flag':
        header=header.replace('FLAG(_collision_test_objects_bit) |','0UL |')
    if fault=='double-height':
        header=mutated(header,'location->position.z+=0.03f;',
            'location->position.z+=0.03f; if(TEST_FLAG(definition->biped.flags,_biped_pill_centered_at_origin_bit))location->position.z+=radius;')
    physics=read('source/physics/collisions.c')
    return (('spawn.inc',code),('coop_spawn_geometry.h',header),
        ('first_spawn.inc',function(read('source/game/players.c'),'players_coop_spawn_first')),
        ('pill.inc',function(physics,'collision_test_pill')),
        ('fix.inc',function(physics,'collision_fix_pill')),
        ('placement.inc',function(read('source/units/bipeds.c'),'biped_adjust_placement')))

@pytest.mark.parametrize('case',CASES)
def test_supported_spawn(case):
    status,output=run(build('coop_spawn_geometry',generated()),case)
    assert status==0,output

@pytest.mark.parametrize('fault,case',[('fallback','cliff'),('bsp-only','occupied'),
    ('master-flag','flat'),('double-height','centered')])
def test_unsafe_spawn_rejected(fault,case):
    status,output=run(build('coop_spawn_geometry',generated(fault)),case)
    assert status==CHECK_FAILED,output
