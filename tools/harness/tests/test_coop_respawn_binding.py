"""Run client respawn recovery with the game's 32-bit ABI as well."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import build, run, function, read
from test_coop_respawn_recovery import CASES, generated


@pytest.mark.parametrize('case', CASES)
def test_respawn_binding(case):
    status, output = run(build('coop_respawn_recovery', generated()), case)
    assert status == 0, output


@pytest.mark.parametrize('case', ('stale_script', 'vehicle', 'cinematic', 'dead', 'respawn', 'healthy', 'debug'))
def test_respawn_camera(case):
    code = function(read('source/camera/director.c'), 'director_choose_camera_game')
    status, output = run(build('coop_respawn_camera', (('under_test.inc', code),)), case)
    assert status == 0, output
