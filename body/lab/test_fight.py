#!/usr/bin/env python3
"""Tests fuer die Bewertung des Kampfes beim Essen. Offline, ohne Minecraft."""
import unittest

import fight


class Judge(unittest.TestCase):
    def test_survives_while_biting(self):
        self.assertTrue(fight.judge(False, True, 1, 3.0)["ok"])

    def test_death_is_red(self):
        self.assertFalse(fight.judge(True, True, 0, 0.0)["ok"])

    def test_never_ate_is_red(self):
        self.assertFalse(fight.judge(False, False, 0, 7.0)["ok"])


if __name__ == "__main__":
    unittest.main()
