"""Execute actual campaign confirmation callbacks and shared host transitions."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from harness import function, read, mutated
ROOT=Path(__file__).resolve().parents[1]
CASES=('host_checkpoint','missing_checkpoint','changed_roster','guest_checkpoint','guest_restart',
       'host_restart','restart_failure','guest_private_reset','guest_private_revert',
       'checkpoint_invalidated','solo_checkpoint','solo_restart','solo_paused',
       'restart_not_playing','restart_no_server','restart_not_coop')

def generated(fault=None):
    code='\n'.join((
        function(read('port/linux/game/network_coop.c'),'network_coop_checkpoint_available'),
        function(read('source/networking/network_server_manager.c'),'network_game_server_port_cooperative_restart'),
        function(read('source/interface/ui_widget_event_handler_functions.c'),'pause_game_restart_at_checkpoint'),
        function(read('source/interface/ui_widget_event_handler_functions.c'),'pause_game_restart_level'),
        function(read('source/main/main.c'),'main_revert_map_private'),
        function(read('source/main/main.c'),'main_reset_map_private')))
    if fault:code=mutated(code,*fault)
    return (('under_test.inc',code),)

class CampaignConfirm(unittest.TestCase):
    def check_cases(self,fault=None,cases=CASES,expected=0):
        compiler=os.environ.get('CC') or shutil.which('cc')
        self.assertTrue(compiler)
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder);(work/'under_test.inc').write_text(generated(fault)[0][1])
            binary=work/'confirm'
            result=subprocess.run([compiler,'-std=gnu99','-Wall','-Werror','-Wno-unused-function',
                '-Wno-unused-variable','-I',str(ROOT/'tools/harness/include'),'-I',str(work),
                str(ROOT/'tools/harness/tests/campaign_confirm.c'),'-o',str(binary)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            for case in cases:
                with self.subTest(case=case):
                    r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10)
                    self.assertEqual(r.returncode,expected,r.stdout+r.stderr)
    def test_confirmations(self):self.check_cases()
    def test_old_rejection(self):
        self.check_cases(('if (!network_coop_checkpoint_available())','if (TRUE)'),('host_checkpoint',),1)
    def test_checkpoint_guard(self):
        self.check_cases(('if (!network_coop_checkpoint_available())','if (FALSE)'),('missing_checkpoint',),1)
    def test_host_authority(self):
        self.check_cases(('if (!server || server->state != _network_game_server_state_ingame || !network_coop_active())','if (FALSE)'),('restart_not_playing',),1)
    def test_shared_reset(self):
        self.check_cases(('if (network_coop_active())\n\t{\n\t\tif (main_coop_host()','if (FALSE)\n\t{\n\t\tif (main_coop_host()'),('host_restart',),1)
    def test_clock_sync(self):
        self.check_cases(('network_coop_reverted(now);','/* removed */'),('host_checkpoint',),1)
    def test_auto_start(self):
        self.check_cases(('network_game_server_port_countdown_begin(server, 0);','/* removed */'),('host_restart',),1)

if __name__=='__main__':unittest.main()
