"""Exercise production spectator selection, input edges and live target handles."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build,function,read,run,mutated,CHECK_FAILED

CASES=('ffa','team','dead','quit','cycle','retarget','respawn','stale','empty','bounds','coop')

def generated(fault=None):
    source=read('port/linux/game/coop_spectate.c')
    names=('spectate_player_allowed','next_living_player','next_pressed','coop_spectating',
           'coop_spectate_unit','coop_spectate_player')
    code='\n'.join(function(source,name) for name in names)
    if fault:code=mutated(code,*fault)
    return (('under_test.inc',code),)

@pytest.mark.parametrize('case',CASES)
def test_spectator(case):
    status,output=run(build('round_spectate',generated()),case)
    assert status==0,output

@pytest.mark.parametrize('fault,case',[
    (('viewer->team_index == subject->team_index','TRUE'),'team'),
    (('subject->quit_out_of_game || ',''),'quit'),
    (('TEST_FLAG(unit->object.damage_flags, _object_dead_bit)','FALSE'),'dead'),
])
def test_negative_control(fault,case):
    status,output=run(build('round_spectate',generated(fault)),case)
    assert status==CHECK_FAILED,output
