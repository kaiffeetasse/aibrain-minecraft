#!/usr/bin/env python3
"""Tests fuer die Bewertung des Essensvorrats. Offline, ohne Minecraft."""
import unittest

import provisions


class Judge(unittest.TestCase):
    def test_refill_before_digging_is_green(self):
        self.assertTrue(provisions.judge("Mache ich", True, False, 0, 8, 8, 5)["ok"])

    def test_digging_before_refill_is_red(self):
        self.assertFalse(provisions.judge("Mache ich", True, False, 0, 0, 8, 5)["ok"])

    def test_never_refilled_is_red(self):
        self.assertFalse(provisions.judge("Mache ich", True, False, 0, None, 0, 5)["ok"])

    def test_missing_acceptance_or_dirt_is_red(self):
        self.assertFalse(provisions.judge(None, True, False, 0, 8, 8, 5)["ok"])
        self.assertFalse(provisions.judge("Mache ich", True, False, 0, 8, 8, 4)["ok"])
        self.assertFalse(provisions.judge("Mache ich", False, False, 0, 8, 8, 5)["ok"])


if __name__ == "__main__":
    unittest.main()
