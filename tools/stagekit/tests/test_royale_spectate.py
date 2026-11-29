"""A real dead LAN client cycles to a survivor and retargets when that player dies."""
import re
import os
from pathlib import Path
import pytest
import shutil
import struct
import subprocess
import runner


@pytest.mark.skipif(not os.environ.get("HALO_SPECTATE_MAP"),reason="needs a playable cache with biped collision and falling damage tags")
def test_eliminated_guest_follows_and_cycles(stagekit,tmp_path):
    host_dir,guest_dir=tmp_path/'host',tmp_path/'guest'
    for folder in (host_dir,guest_dir):
        (folder/'custom_maps').mkdir(parents=True)
        (folder/'maps').mkdir()
        (folder/'maps/ui.map').write_bytes(struct.pack('<II',runner.MAP_HEADER_SIGNATURE,runner.XBOX_MAP_VERSION))
    shutil.copyfile(Path(os.environ['HALO_SPECTATE_MAP']),host_dir/'custom_maps/void.map')
    subprocess.run([str(stagekit),'walk',str(host_dir/'custom_maps/bootstrap.map')],check=True)
    for name in ('void','bootstrap'):
        shutil.copyfile(host_dir/f'custom_maps/{name}.map',guest_dir/f'custom_maps/{name}.map')
    cues=[(12,'unit_kill (unit (list_get (players) 0))'),
          (26,'unit_kill (unit (list_get (players) 1))')]
    games=[]
    try:
        init='map_name custom_maps\\bootstrap\n'
        games.append(runner.launch(host_dir,'echo419-jump','127.34.0.10','127.34.0.11',
            r'host:custom_maps\void:elimination',init=init,HALO_BOTS_SYSTEM_LINK='2',
            HALO_NETWORK_TEST_START='8',**runner.cue_settings(cues,4)))
        games.append(runner.launch(guest_dir,'spectate-cycle','127.34.0.11','127.34.0.10',
            'join',init=init,**runner.cue_settings([],4)))
        start=runner.play_slice(host_dir/'game.log',36,games)
        host=runner.session(host_dir,start,36);guest=runner.session(guest_dir,start,36)
        targets=re.findall(r'Spectator: local 0 watches seat (\d+)',guest.log)
        assert targets==['0','1','2'],guest.tails(50)
        assert guest.deaths(3)==1 and host.deaths(1)==1
        # An eliminated seat does not gain another unit or another life.
        assert all(3 not in second for second in guest.seconds[17:])
        # The camera actually follows the selected survivor, including a moving airborne one.
        checked=0
        for line in guest.log.splitlines():
            tick=runner.TICK.search(line)
            if not tick or int(tick[1])<start+30*30:continue
            camera=re.search(r'\| local 3 camera \(([-.\d]+) ([-.\d]+) ([-.\d]+)\)',line)
            people={int(p):tuple(map(float,(x,y,z))) for p,x,y,z,_ in runner.PLAYER.findall(tick[2]) if x}
            if camera and 2 in people:
                pos=tuple(map(float,camera.groups()))
                assert sum((a-b)**2 for a,b in zip(pos,people[2]))<100,line
                checked+=1
        assert checked>=3,guest.tails(50)
        assert 'EXCEPTION' not in host.debug+guest.debug
    finally:
        for game in games:
            if game.poll() is None:game.kill()
            game.wait(timeout=10)
