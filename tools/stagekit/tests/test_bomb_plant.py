"""Sustained raw X and autonomous bot planting in the real native engine."""
import re
import struct
import subprocess
import pytest
import runner
from test_bomb_startup import team_sites

@pytest.mark.parametrize('fixture', ['a', 'b', 'a-release', 'a-leave', 'bot'])
def test_real_plant(stagekit, tmp_path, fixture):
    (tmp_path/'custom_maps').mkdir()
    (tmp_path/'maps').mkdir()
    (tmp_path/'maps/ui.map').write_bytes(struct.pack('<II',
        runner.MAP_HEADER_SIGNATURE, runner.XBOX_MAP_VERSION))
    path=tmp_path/'custom_maps/void.map'
    subprocess.run([str(stagekit),'walk',str(path),'--multiplayer'],check=True)
    team_sites(path)
    assert runner.validate(path)==0
    subprocess.run([str(stagekit),'walk',str(tmp_path/'custom_maps/bootstrap.map')],check=True)
    game=runner.launch(tmp_path,'bomb-plant-'+fixture,'127.35.0.10','127.35.0.11',
        r'host:custom_maps\void:bomb',init='map_name custom_maps\\bootstrap\n',
        HALO_NETWORK_TEST_START='8',HALO_BOTS_SYSTEM_LINK='1',HALO_BOT_TEAMS='against',
        HALO_BOT_TRACE='1')
    try:
        start=runner.play_slice(tmp_path/'game.log',16,[game])
        session=runner.session(tmp_path,start,16)
        assert 'EXCEPTION' not in session.debug,session.tails(60)
        assert 'network test: bomb fixture' in session.log,session.tails(60)
        plants=re.findall(r'bomb: planted at site ([AB]) in round 1',session.log)
        if fixture.endswith('leave'):
            assert not plants,session.tails(60)
            assert 'reason=left-site' in session.log,session.tails(60)
        else:
            assert len(plants)==1,session.tails(60)
            if fixture!='bot':assert plants==['B' if fixture.startswith('b') else 'A']
            assert 'progress 150/150' in session.log,session.tails(60)
        if fixture.endswith('release'):
            assert 'reason=released' in session.log,session.tails(60)
        if fixture=='bot':
            assert re.search(r'opening carrier slot 1 \(bot\)',session.log),session.tails(60)
    finally:
        if game.poll() is None:game.kill()
        game.wait(timeout=10)
