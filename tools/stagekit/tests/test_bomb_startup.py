"""Real Bomb Run startup with map-location searches, not mocked path builders."""
import re
import struct
import subprocess

import pytest
import runner


def team_sites(path):
    """Add CTF bases and separated starts to StageKit's multiplayer chamber.

    Its tags occupy the end of the file (cache.c), so appended blocks need
    only new block pointers and header lengths. Keep BSP data untouched.
    """
    data = bytearray(path.read_bytes())
    offset, size = struct.unpack_from('<II', data, 16)
    assert offset + size == len(data)
    base = 0x40440000  # cache_file_formats.h: CUSTOM_EDITION_TAG_CACHE_ADDRESS
    refs = []
    for pos in range(offset, len(data) - 52, 4):
        if data[pos:pos+12] == struct.pack('<3f', -.375, -.375, .2):
            ref = data.find(struct.pack('<II', 4, base + pos - offset), offset)
            if ref >= 0:
                refs.append(ref)
    assert len(refs) == 1, refs
    ref = refs[0]
    # scenario_definitions.h: flags follow players, triggers and recordings.
    assert data[ref+36:ref+48] == bytes(12)
    starts = bytearray()
    for team, x in ((0, -30), (1, 30)):
        for index in range(16):
            start = bytearray(0x34)
            struct.pack_into('<4f6h', start, 0, x, (index-8)*3, .2, 0,
                             team, 0, 12, 0, 0, 0)
            starts += start
    struct.pack_into('<II', data, ref, 32, base + len(data) - offset)
    data += starts
    flags = bytearray()
    for team, x in ((0, -30), (1, 30)):
        flag = bytearray(0x94)
        struct.pack_into('<4f2h', flag, 0, x, 0, .2, 0, 0, team)
        flags += flag
    struct.pack_into('<II', data, ref+36, 2, base + len(data) - offset)
    data += flags
    struct.pack_into('<I', data, 8, len(data))
    struct.pack_into('<I', data, 20, len(data) - offset)
    path.write_bytes(data)


@pytest.mark.parametrize('mode', ['bomb', 'slayer'])
def test_nine_bots_and_reachable_sites_start(stagekit, tmp_path, mode):
    (tmp_path/'custom_maps').mkdir()
    (tmp_path/'maps').mkdir()
    (tmp_path/'maps/ui.map').write_bytes(struct.pack('<II',
        runner.MAP_HEADER_SIGNATURE, runner.XBOX_MAP_VERSION))
    path = tmp_path/'custom_maps/void.map'
    subprocess.run([str(stagekit), 'walk', str(path), '--multiplayer'], check=True)
    team_sites(path)
    assert runner.validate(path) == 0
    subprocess.run([str(stagekit), 'walk',
                    str(tmp_path/'custom_maps/bootstrap.map')], check=True)
    game = runner.launch(tmp_path, 'walk', '127.34.0.10', '127.34.0.11',
        'host:custom_maps\\void:'+mode, init='map_name custom_maps\\bootstrap\n',
        HALO_NETWORK_TEST_START='8', HALO_BOTS_SYSTEM_LINK='9',
        HALO_BOT_TEAMS='against', HALO_BOT_SKILL='heroic')
    try:
        start = runner.play_slice(tmp_path/'game.log', 6, [game])
        session = runner.session(tmp_path, start, 6)
        assert game.poll() is None, session.tails()
        assert 'EXCEPTION' not in session.debug, session.tails()
        assert 'player 9:' in session.log, session.tails()
        if mode == 'bomb':
            assert 'bomb: A/B sites validated for both defending teams' in session.log, session.tails()
            patrols = re.findall(r'bomb: patrol slot (\d+) target', session.log)
            assert len(set(patrols)) == 2, session.tails()
            assert 'game over' not in '\n'.join(session.logged()), session.tails()
            assert re.search(r'player 0: .* t0 m0', session.log)
            assert re.search(r'player 9: .* t1 m72', session.log)
    finally:
        if game.poll() is None:
            game.kill()
        game.wait(timeout=10)
