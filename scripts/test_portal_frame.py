#!/usr/bin/env python3
"""Tests fuer scripts/portal_frame.py (offline, ohne RCON)."""
import io
import unittest
from contextlib import redirect_stdout

import portal_frame as pf


class FrameCellsTest(unittest.TestCase):
    def test_two_by_three_without_corners_is_ten_cells(self):
        cells = pf.frame_cells((0, 0, 0), corners=False)
        self.assertEqual(len(cells), 10)
        self.assertEqual(len(set(cells)), 10)
        # Ecken gehoeren nicht dazu
        for corner in [(0, 0, 0), (3, 0, 0), (0, 4, 0), (3, 4, 0)]:
            self.assertNotIn(corner, cells)

    def test_with_corners_is_fourteen(self):
        self.assertEqual(len(pf.frame_cells((0, 0, 0), corners=True)), 14)

    def test_axis_z_spans_z(self):
        cells = pf.frame_cells((10, 62, -470), axis="z", corners=True)
        self.assertTrue(all(c[0] == 10 and c[2] >= -470 for c in cells))
        self.assertEqual(len({c[2] for c in cells}), 4)
        self.assertIn((10, 62, -470), cells)

    def test_inner_cells_are_two_by_three(self):
        inner = pf.inner_cells((0, 0, 0))
        self.assertEqual(len(inner), 6)
        self.assertIn((1, 1, 0), inner)
        self.assertNotIn((0, 1, 0), inner)

    def test_evaluate_splits_present_missing_and_unknown(self):
        cells = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0)]
        answers = {(0, 0, 0): True, (1, 0, 0): False, (2, 0, 0): True, (3, 0, 0): None}
        present, missing, unknown = pf.evaluate(cells, lambda cell, block: answers[cell])
        self.assertEqual(present, [(0, 0, 0), (2, 0, 0)])
        self.assertEqual(missing, [(1, 0, 0)])
        self.assertEqual(unknown, [(3, 0, 0)])

    def test_main_reports_missing_and_exit_code(self):
        cells = pf.frame_cells((0, 0, 0), corners=False)
        present = cells[:-1]
        orig = pf.make_probe
        pf.make_probe = lambda *a, **k: (lambda cell, block: cell in present)
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = pf.main(["--origin", "0", "0", "0"])
        finally:
            pf.make_probe = orig
        out = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("9/10 Obsidian", out)
        self.assertIn("RAHMEN UNVOLLSTAENDIG", out)

    def test_main_ok_when_all_ten_present(self):
        cells = pf.frame_cells((0, 0, 0), corners=False)
        orig = pf.make_probe
        pf.make_probe = lambda *a, **k: (lambda cell, block: True)
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = pf.main(["--origin", "0", "0", "0", "--json"])
        finally:
            pf.make_probe = orig
        self.assertEqual(rc, 0)
        self.assertIn('"ok": true', buf.getvalue())
        self.assertEqual(len(cells), 10)


if __name__ == "__main__":
    unittest.main()
