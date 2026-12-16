#!/usr/bin/env python3
"""Tests fuer die Bewertung bei wenig Leben. Offline, ohne Minecraft."""
import unittest

import wounded

HERE, NEAR, FAR = [0.0, 64.0, 0.0], [3.0, 64.0, 0.0], [0.0, 64.0, 12.0]


class Judge(unittest.TestCase):
    def test_wounded_and_gone_is_green(self):
        self.assertEqual(wounded.judge([HERE, NEAR, FAR], 6.0, False),
                         {"ok": True, "moved": 12.0, "health": 6.0, "died": False})

    def test_standing_still_is_red(self):
        self.assertFalse(wounded.judge([HERE, HERE, NEAR], 6.0, False)["ok"])

    def test_healed_is_red(self):
        self.assertFalse(wounded.judge([HERE, FAR], 11.0, False)["ok"])

    def test_dead_is_red(self):
        self.assertFalse(wounded.judge([HERE, FAR], 6.0, True)["ok"])


if __name__ == "__main__":
    unittest.main()
