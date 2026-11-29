"""Insertion physics and malformed host projections use production helpers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class RoyaleDropTest(unittest.TestCase):
    def test_suit_descent_and_host_projection(self):
        with tempfile.TemporaryDirectory() as folder:
            binary=Path(folder)/'drop'
            subprocess.run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror',
                '-ffp-contract=off','-iquote','port/linux/game','-iquote','port/linux/include',
                'tools/lan/battle_royale_drop_test.c','-lm','-o',str(binary)],cwd=ROOT,check=True)
            subprocess.run([str(binary)],check=True)

if __name__=='__main__':unittest.main()
