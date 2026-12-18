#!/usr/bin/env python3
"""Tests fuer die Bewertung der Bogen-Schüsse. Offline, ohne Minecraft."""
import unittest

import bow


class Judge(unittest.TestCase):
    def test_hit_with_one_arrow_is_green(self):
        self.assertEqual(bow.judge(0, 1, 8, 7), {"ok": True, "target_hits": 1, "arrows_shot": 1})

    def test_no_hit_is_red(self):
        self.assertFalse(bow.judge(0, 0, 8, 7)["ok"])

    def test_hit_without_shooting_is_red(self):
        self.assertFalse(bow.judge(0, 1, 8, 8)["ok"])

    def test_moving_skeleton_needs_a_kill_and_an_arrow(self):
        self.assertEqual(bow.judge_moving(True, 8, 7), {"ok": True, "killed": True, "arrows_shot": 1})
        self.assertFalse(bow.judge_moving(False, 8, 7)["ok"])
        self.assertFalse(bow.judge_moving(True, 8, 8)["ok"])


if __name__ == "__main__":
    unittest.main()
