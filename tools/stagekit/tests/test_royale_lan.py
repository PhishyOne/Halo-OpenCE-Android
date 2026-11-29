"""Two real native peers with sixteen host bots, using only authored fixtures."""
import re
import shutil
import struct
import subprocess

import runner


def test_host_insertion_and_circle_reach_guest(stagekit,tmp_path):
    folders=[tmp_path/'host',tmp_path/'guest']
    for folder in folders:
        (folder/'custom_maps').mkdir(parents=True)
        (folder/'maps').mkdir()
        (folder/'maps/ui.map').write_bytes(struct.pack('<II',runner.MAP_HEADER_SIGNATURE,runner.XBOX_MAP_VERSION))
    subprocess.run([str(stagekit),'royale_crossroads',str(folders[0]/'custom_maps/void.map'),'--multiplayer'],check=True)
    shutil.copyfile(folders[0]/'custom_maps/void.map',folders[1]/'custom_maps/void.map')
    subprocess.run([str(stagekit),'walk',str(folders[0]/'custom_maps/bootstrap.map')],check=True)
    shutil.copyfile(folders[0]/'custom_maps/bootstrap.map',folders[1]/'custom_maps/bootstrap.map')
    games=[]
    try:
        settings=runner.cue_settings([],18)
        bootstrap='map_name custom_maps\\bootstrap\n'
        games.append(runner.launch(folders[0],'echo419-jump','127.33.0.10','127.33.0.11',
            r'host:custom_maps\void:elimination',init=bootstrap,HALO_NETWORK_TEST_START='8',HALO_BOTS_SYSTEM_LINK='16',**settings))
        games.append(runner.launch(folders[1],'echo419-wait','127.33.0.11','127.33.0.10',
            'join',init=bootstrap,HALO_NETWORK_TEST_START='8',**settings))
        start=runner.play_slice(folders[0]/'game.log',118,games)
        host=runner.session(folders[0],start,118)
        guest=runner.session(folders[1],start,118)
        assert 'Echo 419: boarded 18' in host.log,host.tails()
        assert len(re.findall(r'Echo 419: dropped seat \d+ at tick',host.log))==18
        assert len(re.findall(r'Echo 419: landed at tick',host.log))==18,host.tails()
        assert 'Halo Royale: host map active; storm 1' in host.log
        assert 'client host projection landed 0 elimination 1' in guest.log,guest.tails()
        assert 'client host projection landed 1 elimination 1' in guest.log,guest.tails()
        local=re.findall(r'\| local (\d+) camera',guest.log)
        assert local,guest.tails()
        assert f'client seat {local[-1]} insertion phase 2' in guest.log,guest.tails()
        assert 'Zone 1 closes in' in host.log and 'the host: Zone 1 closes in' in guest.debug
        finish=re.search(r'host map active; storm 1, finish ([-.\d]+) ([-.\d]+)',host.log)
        assert finish and f'finish {finish[1]} {finish[2]}' in guest.log
        assert 'EXCEPTION' not in host.debug+guest.debug
        assert host.deaths(0)==guest.deaths(int(local[-1]))==0
        # Read the real observer on both machines: while aboard it clears the
        # hull and sits above the rider; landing restores the ordinary view.
        for session in (host, guest):
            samples = []
            for line in session.log.splitlines():
                camera = re.search(r'\| local (\d+) camera \(([-.\d]+) ([-.\d]+) ([-.\d]+)\)', line)
                if not camera:
                    continue
                player = re.search(r'player '+camera[1]+r': \(([-.\d]+) ([-.\d]+) ([-.\d]+)\)', line)
                if player:
                    samples.append((tuple(map(float, player.groups())), tuple(map(float, camera.groups()[1:]))))
            assert len(samples) > 3, session.tails()
            for player, camera in samples[:3]:
                assert player[2] > 150
                assert sum((camera[k]-player[k])**2 for k in (0, 1)) > 20**2
                assert 8 < camera[2]-player[2] < 13
            player, camera = samples[-1]
            assert player[2] < 80 and sum((a-b)**2 for a, b in zip(player, camera)) < 4**2
    finally:
        for game in games:
            if game.poll() is None:game.kill()
            game.wait(timeout=10)
