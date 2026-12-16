import unittest

import crystal

GROUND = crystal.GROUND


class Judge(unittest.TestCase):
    def shot(self, gone=True, arrows=60, health=20.0, died=False, y=GROUND):
        return crystal.judge_shot(gone, arrows, health, died, y)["ok"]

    def climb(self, gone=True, arrows=64, health=20.0, died=False, y=GROUND):
        return crystal.judge_climb(gone, arrows, health, died, y)["ok"]

    def test_crystal_must_be_gone(self):
        self.assertTrue(self.shot())
        self.assertFalse(self.shot(gone=False))
        self.assertTrue(self.climb())
        self.assertFalse(self.climb(gone=False))

    def test_tower_needs_an_arrow(self):
        self.assertFalse(self.shot(arrows=crystal.ARROWS))

    def test_bot_must_stay_healthy(self):
        for judge in (self.shot, self.climb):
            self.assertFalse(judge(died=True))
            self.assertFalse(judge(health=crystal.HEALTHY - 1))

    def test_must_be_back_on_the_ground(self):
        self.assertFalse(self.climb(y=GROUND + 17))
        self.assertFalse(self.shot(y=GROUND + 17))


class Tower(unittest.TestCase):
    def test_cage_has_the_shape_of_the_game(self):
        """5 mal 5, vier hoch, mit Dach und ohne Boden: 3 Ringe zu 16 und ein Deckel mit 25."""
        self.assertEqual(len(crystal.cage(0)), 3 * 16 + 25)

    def test_tower_is_round(self):
        self.assertEqual(len(crystal.disc(2)), 21)


if __name__ == "__main__":
    unittest.main()
