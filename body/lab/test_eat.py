#!/usr/bin/env python3
"""Tests fuer die Bewertung der Ess-Versuche. Offline, ohne Minecraft."""
import unittest

import eat


def line(biting, left, shield=False):
    return (f"[00:00:00] [Render thread/INFO]: [STDOUT]: [eat] t=1 hp=7.0 food=15 hand=minecraft:cooked_rabbit "
            f"biting={str(biting).lower()} left={left} shielding={str(shield).lower()} chain=User Tasks")


BITE = [line(False, 0)] + [line(True, n) for n in range(31, -1, -1)]


class Judge(unittest.TestCase):
    def test_finished_bite_is_green(self):
        self.assertEqual(eat.judge(BITE + [line(False, 0)], died=False),
                         {"ok": True, "bites": 1, "by_shield": 0, "other": 0, "died": False})

    def test_bite_that_ends_the_log_is_green(self):
        # Satt: danach schreibt der Mod keine Zeile mehr.
        self.assertTrue(eat.judge(BITE, died=False)["ok"])

    def test_abort_by_shield_is_red(self):
        result = eat.judge(BITE[:10] + [line(False, 0, shield=True)] + BITE, died=False)
        self.assertEqual((result["ok"], result["bites"], result["by_shield"]), (False, 2, 1))

    def test_other_abort_is_reported_but_not_red(self):
        result = eat.judge(BITE[:10] + [line(False, 0)] + BITE, died=False)
        self.assertEqual((result["ok"], result["by_shield"], result["other"]), (True, 0, 1))

    def test_no_bite_is_red(self):
        self.assertFalse(eat.judge([], died=False)["ok"])
        self.assertFalse(eat.judge([line(False, 0)] * 5, died=False)["ok"])

    def test_death_is_red(self):
        self.assertFalse(eat.judge(BITE, died=True)["ok"])

    def test_other_log_lines_are_ignored(self):
        self.assertTrue(eat.judge(["[dmg] 20 -> 17", "biting=true"] + BITE, died=False)["ok"])


if __name__ == "__main__":
    unittest.main()
