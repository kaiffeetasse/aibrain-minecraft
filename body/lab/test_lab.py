#!/usr/bin/env python3
"""Tests fuer die Auswahl der Labortests. Offline, ohne Minecraft."""
import unittest
from unittest import mock

import lab


class Green(unittest.TestCase):
    def test_only_recorded_and_fully_passed(self):
        tests = {"U1.2": {"passed": 16, "of": 16}, "E8.4": {"passed": 7, "of": 8}, "U1.1": {"passed": 1, "of": 1}}
        self.assertEqual(lab.green(tests), ["U1.2"])

    def again(self, *passed):
        """U12.4 hat zwei Lagen: erst 3 Durchgaenge je Lage, also 6, bei Rot noch einmal 16."""
        with mock.patch.object(lab, "play", side_effect=passed) as play, mock.patch("builtins.print"):
            return lab.still_green("U12.4", 3), [call.args for call in play.call_args_list]

    def test_green_is_played_once(self):
        self.assertEqual(self.again(6), (True, [("U12.4", 3)]))

    def test_one_rare_failure_needs_a_full_clean_repeat(self):
        self.assertEqual(self.again(5, 16), (True, [("U12.4", 3), ("U12.4", 8)]))

    def test_failing_again_is_red(self):
        self.assertFalse(self.again(5, 15)[0])


if __name__ == "__main__":
    unittest.main()
