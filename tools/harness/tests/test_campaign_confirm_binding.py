"""Campaign confirmation callbacks with the game's 32-bit ABI."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build,run
from test_campaign_confirm import CASES,generated

@pytest.mark.parametrize('case',CASES)
def test_campaign_confirmation(case):
    status,output=run(build('campaign_confirm',generated()),case)
    assert status==0,output
