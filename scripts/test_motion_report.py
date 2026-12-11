"""Unit tests für F-031: (0,0,0) beim Join ist kein Sprung.

Kein Server, kein Client: die Tests speisen die echten Zeilen aus
`state/motion-2026-12-11.jsonl` (1,38-Block-Sprint und der 835,86-Block-Join)
in die Auswertung und prüfen, dass nur der echte Sprung als Sprung zählt.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import motion_log  # noqa: E402
import motion_report  # noqa: E402

SPRINT = {"type": "jump", "from": [675.87, 63.0, -486.5], "to": [677.24, 63.0, -486.7],
          "delta": 1.38, "dt_ms": 253, "path": 9, "detail": "path 5/9 (0.8 blocks)",
          "ts": "2026-12-11T12:12:44.944"}
JOIN = {"type": "jump", "from": [0.0, 0.0, 0.0], "to": [676.82, 63.0, -486.43],
        "delta": 835.86, "dt_ms": 253, "speed": 3298.9, "path": 0, "detail": "idle",
        "ts": "2026-12-11T13:53:36.886"}
MOVE = {"type": "move", "x": 676.82, "y": 63.0, "z": -486.43, "yaw": 0.0, "path": 0,
        "detail": "idle", "ts": "2026-12-11T13:53:37.0"}


class OriginTest(unittest.TestCase):
    def test_origin_detected(self):
        self.assertTrue(motion_log.at_origin([0, 0, 0]))
        self.assertTrue(motion_log.at_origin([0.0, 0.004, -0.0]))

    def test_real_position_is_not_origin(self):
        self.assertFalse(motion_log.at_origin([676.82, 63.0, -486.43]))
        self.assertFalse(motion_log.at_origin([0.2, 0.0, 0.0]))


class SplitTest(unittest.TestCase):
    def test_join_is_not_a_jump(self):
        jumps, joins = motion_report.split_jumps([SPRINT, JOIN, MOVE])
        self.assertEqual(jumps, [SPRINT])
        self.assertEqual(joins, [JOIN])

    def test_report_prints_join_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            day = "2026-12-11"
            with open(os.path.join(tmp, f"motion-{day}.jsonl"), "w", encoding="utf-8") as handle:
                for entry in (SPRINT, JOIN, MOVE):
                    handle.write(json.dumps(entry) + "\n")
            out = io.StringIO()
            with mock.patch.object(motion_report, "STATE", tmp), \
                    mock.patch.object(motion_report, "restarts", return_value=[]), \
                    mock.patch.object(sys, "argv", ["motion_report.py", "--day", day]), \
                    redirect_stdout(out):
                self.assertEqual(motion_report.main(), 0)
            text = out.getvalue()
            self.assertIn("Joins (Position 0,0,0", text)
            self.assertIn("835.9 Blöcke bis zur echten Position", text)
            # Der Join darf nicht als Sprung in der Stundenstatistik landen.
            self.assertNotIn("13:00 1×", text)


if __name__ == "__main__":
    unittest.main()
