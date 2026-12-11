"""Run actual client replica, control and camera recovery without game assets."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from harness import function, read, mutated

ROOT = Path(__file__).resolve().parents[1]
CASES = ('dead_replica', 'host_dead', 'remote', 'unowned', 'multiplayer', 'healthy',
         'nonunit', 'allocation_failure', 'controls', 'remote_controls',
         'cached_camera', 'between_packets', 'cinematic', 'joining', 'silence', 'not_client')


def generated(fault=None):
    objects = read('port/linux/game/network_objects.c')
    coop = read('port/linux/game/network_coop.c')
    code = '\n'.join((function(objects, 'distributed_client_recreate_coop_unit'),
                      function(objects, 'distributed_client_create'),
                      function(read('port/linux/game/network_distributed.c'), 'distributed_client_attach_unit'),
                      function(coop, 'client_host_camera_set'),
                      function(coop, 'network_coop_client_tick')))
    if fault:
        code = mutated(code, *fault)
    return (('under_test.inc', code),)


class CoopRespawnRecovery(unittest.TestCase):
    def run_cases(self, fault=None, cases=CASES, expected=0):
        compiler = os.environ.get('CC') or shutil.which('cc')
        self.assertTrue(compiler)
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / 'under_test.inc').write_text(generated(fault)[0][1])
            binary = work / 'recovery'
            compilation = subprocess.run([compiler, '-std=gnu99', '-Wall', '-Werror', '-Wno-unused-function',
                            '-Wno-unused-variable', '-Wno-misleading-indentation',
                            '-I', str(ROOT / 'tools/harness/include'), '-I', str(work),
                            str(ROOT / 'tools/harness/tests/coop_respawn_recovery.c'), '-o', str(binary)],
                           capture_output=True, text=True)
            self.assertEqual(0, compilation.returncode, compilation.stderr)
            for case in cases:
                with self.subTest(case=case, fault=fault):
                    result = subprocess.run([str(binary), case], capture_output=True, text=True)
                    self.assertEqual(expected, result.returncode, result.stdout + result.stderr)

    def test_recovery(self):
        self.run_cases()

    def test_old_corpse_reuse_fails(self):
        self.run_cases(('!distributed_client_recreate_coop_unit(existing, change)', 'TRUE'),
                       ('dead_replica',), 1)

    def test_old_camera_cache_fails(self):
        self.run_cases(('coop_presentation.host_camera == host_camera &&\n\t\t(*director_camera_scripted != FALSE) == host_camera',
                        'coop_presentation.host_camera == host_camera'), ('cached_camera',), 1)

    def test_missing_control_repair_fails(self):
        self.run_cases(('else if (network_coop_active() && player->local_player_index != NONE &&',
                        'else if (FALSE && player->local_player_index != NONE &&'), ('controls',), 1)

    def test_missing_tick_recovery_fails(self):
        self.run_cases(('if (!coop_presentation.cinematic_started && !coop_spectate_nothing_to_watch(0))',
                        'if (FALSE)'), ('between_packets',), 1)

    def test_missing_cinematic_guard_fails(self):
        self.run_cases(('if (!coop_presentation.cinematic_started && !coop_spectate_nothing_to_watch(0))',
                        'if (!coop_spectate_nothing_to_watch(0))'), ('cinematic',), 1)


if __name__ == '__main__':
    unittest.main()
