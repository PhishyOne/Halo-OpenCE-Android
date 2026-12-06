"""A guest tap uses the replicated skip offer and reaches host vote logic."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest
from tools.harness import function

ROOT=Path(__file__).resolve().parents[1]

class CoopTouchSkipTest(unittest.TestCase):
    def test_guest_tap_and_host_vote_rules(self):
        coop=(ROOT/'port/linux/game/network_coop.c').read_text()
        predicate=function((ROOT/'port/linux/game/touch_game.c').read_text(),'touch_game_cinematic_skippable')
        pieces=[function(coop,n) for n in ('network_coop_skip_offered','network_coop_vote_skip',
                'skip_vote_clear','host_count_skip_votes','network_coop_handle_skip_vote')]
        held=re.search(r'\bSKIP_VOTE_HELD_TICKS\s*=\s*([^,]+),',coop).group(1)
        code='enum {SKIP_VOTE_HELD_TICKS='+held+'};\n'+'\n'.join(pieces)+'\n'+predicate+'\n'+function(
            (ROOT/'port/linux/src/touch_input.c').read_text(),'touch_input_gamepad')
        player=function((ROOT/'source/game/player_control.c').read_text(),
                        'player_control_action_test_check_reset_input_blob')
        self.assertIn('cinematic_can_be_skipped() || network_coop_skip_offered()',player)
        self.assertIn('network_coop_vote_skip()',player)
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder);(work/'coop_touch_skip.inc').write_text(code)
            built=subprocess.run([os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Wextra','-Werror',
                '-Wno-unused-function','-I',str(work),str(ROOT/'tools/harness/tests/coop_touch_skip.c'),
                '-o',str(work/'test')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            for case in ('guest','guards','chat','guest-majority','host-vote','offer-lifecycle'):
                with self.subTest(case=case):
                    run=subprocess.run([str(work/'test'),case],capture_output=True,text=True,timeout=10)
                    self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            # The old host-local predicate must reject the same guest tap.
            old=predicate.replace('cinematic_can_be_skipped() || network_coop_skip_offered()',
                                  'cinematic_can_be_skipped()')
            self.assertNotEqual(old,predicate,'negative control must restore the old local-only guard')
            if old!=predicate:
                (work/'coop_touch_skip.inc').write_text(code.replace(predicate,old))
                built=subprocess.run([os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Wextra','-Werror',
                    '-Wno-unused-function','-I',str(work),str(ROOT/'tools/harness/tests/coop_touch_skip.c'),
                    '-o',str(work/'broken')],capture_output=True,text=True)
                self.assertEqual(built.returncode,0,built.stderr)
                run=subprocess.run([str(work/'broken'),'guest'],capture_output=True,text=True)
                self.assertNotEqual(run.returncode,0,'old client tap guard escaped the regression')

if __name__=='__main__':unittest.main()
