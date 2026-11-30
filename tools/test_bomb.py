"""Actual Bomb Run game engine and state policy, fake world and integration guards."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest
from tools.harness import function

ROOT=Path(__file__).resolve().parents[1]
GAME=ROOT/"port/linux/game"

class BombTests(unittest.TestCase):
    def test_native_engine_and_wire(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            src=(GAME/"bomb.c").read_text()
            src=re.sub(r'^#include .*$', '',src,flags=re.M)
            (work/"bomb_impl.inc").write_text(src)
            cmd=[os.environ.get("CC","cc"),"-std=gnu99","-Wall","-Wextra","-Werror",
                 "-Wno-unused-function","-I",str(work),"-I",str(GAME),
                 str(ROOT/"tools/harness/tests/bomb.c"),"-o",str(work/"bomb-test"),"-lm"]
            built=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run([str(work/"bomb-test")],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            print(run.stdout.strip())

    def test_production_geometry_helpers(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            src=(GAME/"bots.c").read_text()
            (work/"bomb_routes.inc").write_text("\n".join(function(src,name) for name in
                ("bots_objective_route","bots_objective_cover","bots_objective_patrol")))
            cmd=[os.environ.get("CC","cc"),"-std=gnu99","-Wall","-Wextra","-Werror",
                 "-I",str(work),str(ROOT/"tools/harness/tests/bomb_routes.c"),"-lm","-o",str(work/"test")]
            built=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run([str(work/"test")],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            print(run.stdout.strip())


if __name__=="__main__": unittest.main()
