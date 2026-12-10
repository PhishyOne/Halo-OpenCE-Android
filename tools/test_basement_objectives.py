"""Objective placement on synthetic floors; no game assets are embedded."""
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

pytest.importorskip('reclaimer')
sys.path.insert(0,str(Path(__file__).parent))
from reclaimer.hek.defs.scnr import scnr_def
from map_splice import Box,Polygon,subtract_boxes
from basement_objectives import Ground,configure


def fixture():
    floor=Polygon([[-10,-10,0],[50,-10,0],[50,10,0],[-10,10,0]],0)
    holes=[Box('shaft',np.array([x,0,0]),np.eye(3),np.array([.55,.55,1.])) for x in (0,40)]
    polygons=subtract_boxes([floor],holes)
    tree=SimpleNamespace(point=lambda p:-1 if p[2]<0 else -2147483648)
    return polygons,tree


def test_objectives_cannot_stand_over_a_floor_hole():
    polygons,tree=fixture();ground=Ground(polygons,tree)
    assert ground.standing([0,0,.15]) is None
    assert ground.standing([1.2,0,.15])==pytest.approx([1.2,0,0])


def test_playtest_has_safe_flags_six_hills_and_mode_specific_lower_starts():
    scenario=scnr_def.build();data=scenario.data.tagdata
    for team,x in enumerate((0,40)):
        data.netgame_flags.STEPTREE.append();flag=data.netgame_flags.STEPTREE[-1]
        flag.type.set_to('ctf_flag');flag.team_index=team;flag.position[:]=[x,0,.15]
    for hill in (0,1,4):
        for x,y in ((5,-1),(7,-1),(7,1),(5,1)):
            data.netgame_flags.STEPTREE.append();flag=data.netgame_flags.STEPTREE[-1]
            flag.type.set_to('hill_flag');flag.team_index=hill;flag.position[:]=[x,y,0]
    data.netgame_flags.STEPTREE.append();data.netgame_flags.STEPTREE[-1].type.set_to('oddball_ball_spawn')
    data.netgame_flags.STEPTREE[-1].position[:]=[0,0,.15]
    data.player_starting_locations.STEPTREE.append();start=data.player_starting_locations.STEPTREE[-1]
    start.type_0.set_to('all_games_except_ctf_and_race');start.position[:]=[2,0,.05]
    data.netgame_equipments.STEPTREE.append()
    data.netgame_equipments.STEPTREE[-1].item_collection.filepath=r'item collections\single weapons\shotgun'
    donor=scnr_def.build()
    for x in range(10,32,2):
        donor.data.tagdata.player_starting_locations.STEPTREE.append()
        donor.data.tagdata.player_starting_locations.STEPTREE[-1].position[:]=[x,0,.1]
    survey={'rotation':np.eye(3).tolist(),'translation':[0,0,0],
            'openings':[[0,0,0],[40,0,0]],'ramp_entries':[],
            'donor_floor':0,'donor_room_entries':[[10,0,.1],[30,0,.1]]}
    result=configure(scenario,donor,*fixture(),survey)
    assert set(result['ctf'])=={'0','1'}
    assert all(abs(p[0]-x)>=1 for p,x in zip(result['ctf'].values(),(0,40)))
    assert set(result['hill_ids'])==set(range(6))
    assert result['oddball_spawns']==4
    assert len(result['basement_starts'])==8
    for p in data.player_starting_locations.STEPTREE[-8:]:
        assert [p.type_0.enum_name,p.type_1.enum_name,p.type_2.enum_name]==['slayer','king','oddball']
    assert len(data.netgame_equipments.STEPTREE)==3
