#!/usr/bin/env python3
"""Tests fuer die Bewertung bei doppelter Ruestung. Offline, ohne Minecraft."""
import unittest

import armor

HERE, NEAR, FAR = [0.0, 64.0, 0.0], [3.0, 64.0, 0.0], [0.0, 64.0, 12.0]


class Judge(unittest.TestCase):
    def test_worn_and_gone_is_green(self):
        self.assertEqual(armor.judge(True, [HERE, NEAR, FAR]), {"ok": True, "worn": True, "moved": 12.0})

    def test_standing_still_is_red(self):
        self.assertFalse(armor.judge(True, [HERE, HERE, NEAR])["ok"])

    def test_without_armor_is_red(self):
        self.assertFalse(armor.judge(False, [HERE, FAR])["ok"])


if __name__ == "__main__":
    unittest.main()
