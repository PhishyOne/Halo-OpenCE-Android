"""Run client respawn recovery with the game's 32-bit ABI as well."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import build, run
from test_coop_respawn_recovery import CASES, generated


@pytest.mark.parametrize('case', CASES)
def test_respawn_binding(case):
    status, output = run(build('coop_respawn_recovery', generated()), case)
    assert status == 0, output
