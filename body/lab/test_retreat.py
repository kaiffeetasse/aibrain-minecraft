#!/usr/bin/env python3
"""Tests fuer die Bewertung des Rueckzugs. Offline, ohne Minecraft."""
import unittest

import retreat


class Judge(unittest.TestCase):
    def test_retreat_wall_heal_continue(self):
        self.assertTrue(retreat.judge(False, True, True, True, True)["ok"])

    def test_death_is_red(self):
        self.assertFalse(retreat.judge(True, True, True, True, True)["ok"])

    def test_missing_step_is_red(self):
        self.assertFalse(retreat.judge(False, True, True, True, False)["ok"])
        self.assertFalse(retreat.judge(False, True, False, True, True)["ok"])
        self.assertFalse(retreat.judge(False, True, True, False, True)["ok"])


if __name__ == "__main__":
    unittest.main()
