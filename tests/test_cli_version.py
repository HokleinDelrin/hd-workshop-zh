"""顶层 --version 的离线回归：只打印包版本，不联网、不落盘。"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

from workshop import __version__


class CliVersionTest(unittest.TestCase):
    def test_version_flag_prints_package_version(self):
        root = Path(__file__).resolve().parent.parent
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "workshop", "--version"],
            cwd=root, env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "workshop-zh 1.0.0\n")
        self.assertEqual(proc.stderr, "")
        self.assertEqual(__version__, "1.0.0")
