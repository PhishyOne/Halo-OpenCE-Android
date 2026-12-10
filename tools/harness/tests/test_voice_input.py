"""Actual touch/keyboard voice bridge, capture gating and Android host reads."""
import pytest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from harness import build, read, function, run, CHECK_FAILED, mutated

def generated(fault=False):
    code=function(read('port/linux/game/network_voice.c'),'network_voice_update')
    if fault:
        code=mutated(code,'voice_microphone_wanted = voice_may_talk() && (open_mic || held);',
            'if(voice_may_talk() && (open_mic || held))voice_microphone_wanted=TRUE;')
    return (('update.inc',code),
        ('host_read.inc',function(read('port/android/host/host_touch.c'),'host_touch_read')),
        ('touch_talk.inc',function(read('port/linux/src/touch_input.c'),'touch_input_push_to_talk')),
        ('held.inc',function(read('port/linux/src/xinput_sdl.c'),'halo_push_to_talk_held')))

@pytest.mark.parametrize('case',['touch-release','open-to-manual','menus','keyboard-controller',
    'host-policy','chat-console','session','tap-stretch','radio-cues'])
def test_voice_input(case):
    status,output=run(build('voice_input',generated()),case)
    assert status==0,output

def test_old_capture_latch_rejected():
    status,output=run(build('voice_input',generated(True)),'touch-release')
    assert status==CHECK_FAILED,output
