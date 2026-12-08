#!/usr/bin/env python3
"""Tests for the cross-job cron lock (no repo state touched)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cron_lock.py"


class CronLockTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "AIBRAIN_LOCK_PATH": str(Path(self.dir.name) / "cron.lock")}

    def tearDown(self) -> None:
        self.dir.cleanup()

    def run_cli(self, *args: str) -> tuple[int, dict]:
        result = subprocess.run([sys.executable, str(SCRIPT), *args],
                                capture_output=True, text=True, env=self.env)
        return result.returncode, json.loads(result.stdout or "{}")

    def test_acquire_busy_release(self) -> None:
        code, out = self.run_cli("acquire", "--track", "core")
        self.assertEqual((code, out["acquired"]), (0, True))
        code, out = self.run_cli("acquire", "--track", "product")
        self.assertEqual(code, 3)
        self.assertFalse(out["acquired"])
        code, out = self.run_cli("release")
        self.assertEqual((code, out["released"]), (0, True))
        code, out = self.run_cli("acquire", "--track", "product")
        self.assertEqual((code, out["acquired"]), (0, True))

    def test_stale_lock_is_taken_over(self) -> None:
        lock = Path(self.env["AIBRAIN_LOCK_PATH"])
        lock.write_text(json.dumps({"pid": 1, "host": "x", "started": time.time() - 9999, "track": "core"}))
        code, out = self.run_cli("acquire", "--track", "core", "--ttl", "60")
        self.assertEqual((code, out["acquired"]), (0, True))

    def test_status_reports_free(self) -> None:
        code, out = self.run_cli("status")
        self.assertEqual((code, out["locked"]), (0, False))


if __name__ == "__main__":
    unittest.main()
