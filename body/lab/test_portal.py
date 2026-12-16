#!/usr/bin/env python3
"""Tests fuer die Bewertung der Schnellreise. Offline, ohne Minecraft."""
import unittest

import portal

FAR, NEAR = ("the_nether", [89.0, 66.0, 100.0]), ("the_nether", [103.0, 66.0, 100.0])
HOME = ("overworld", [800.0, -60.0, 800.0])


class Judge(unittest.TestCase):
    def test_through_own_portal_is_green(self):
        self.assertEqual(portal.judge([FAR, HOME]), {"ok": True, "arrived": True, "distance": 11.0})

    def test_waiting_in_the_nether_is_red(self):
        self.assertFalse(portal.judge([FAR, FAR])["ok"])

    def test_portal_at_the_target_proves_nothing(self):
        self.assertFalse(portal.judge([NEAR, HOME])["ok"])


if __name__ == "__main__":
    unittest.main()
