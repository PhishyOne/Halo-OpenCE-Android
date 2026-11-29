"""Real CE loader conversion and engine maths, with optional local map inspection."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from tools.harness import function
ROOT=Path(__file__).resolve().parents[1]
class CeProjectileVelocityTest(unittest.TestCase):
    def test_converter_and_native_flight_maths(self):
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder)
            maths=(ROOT/'source/math/real_math.h').read_text()
            runtime=function((ROOT/'source/items/projectiles.c').read_text(),'projectile_calculate_deceleration_from_distances')
            runtime+='\n'+function(maths,'magnitude_squared3d').replace('__inline','static')
            runtime+='\n'+function(maths,'magnitude3d').replace('__inline','static')
            (work/'projectile_runtime.inc').write_text(runtime)
            command=[os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Wextra','-Werror','-Wno-multichar',
                     '-I',str(work),'-I',str(ROOT/'port/linux/game'),str(ROOT/'port/linux/game/cache_file_formats.c'),
                     str(ROOT/'tools/harness/tests/ce_projectile_velocity.c'),'-lm','-o',str(work/'test')]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            args=[str(work/'test')]
            if os.environ.get('HALO_H2_MAP'):args.append(os.environ['HALO_H2_MAP'])
            result=subprocess.run(args,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            print(result.stdout.strip())
if __name__=='__main__':unittest.main()
