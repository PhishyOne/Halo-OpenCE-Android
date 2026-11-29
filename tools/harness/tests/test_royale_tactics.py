"""Weapon priority, safe rotation and real occlusion/path checks for Royale cover."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build,function,read,run,mutated,CHECK_FAILED

CASES=('unarmed','already-looting','unsafe-rotation','cover','open-ground','inaccessible','healthy','bounded')

def generated(fault=None):
    code=function(read('port/linux/game/bots.c'),'bots_royale_goal')
    if fault:code=mutated(code,*fault)
    return (('under_test.inc',code),)

@pytest.mark.parametrize('case',CASES)
def test_goal(case):
    status,output=run(build('royale_tactics',generated()),case)
    assert status==0,output

@pytest.mark.parametrize('fault,case',[
    (('!battle_royale_island_can_loot(&tick->position)','FALSE'),'unsafe-rotation'),
    (('if(bots_line_of_sight(tick->player->unit_index,&eye,&threat,NONE))','if(FALSE)'),'open-ground'),
    (('if(!bots_objective_route(&tick->position,&point,&ground))','if(bots_objective_route(&tick->position,&point,&ground) && FALSE)'),'inaccessible'),
])
def test_negative_control(fault,case):
    status,output=run(build('royale_tactics',generated(fault)),case)
    assert status==CHECK_FAILED,output
