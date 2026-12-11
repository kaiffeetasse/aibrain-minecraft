"""Tests für scripts/pour_plan.py — reine Rechnung auf einem synthetischen Profil."""
import unittest

import pour_plan as p


def grid(w, h, sources, extra=None):
    g = {}
    for x in range(w):
        for z in range(h):
            g[(x, p.SRC_Y, z)] = "L0" if (x, z) in sources else "s"
            g[(x, p.LID_Y, z)] = "s"
            g[(x, p.FEET_Y, z)] = "s"
            g[(x, p.FEET_Y + 1, z)] = "s"
    for k, v in (extra or {}).items():
        g[k] = v
    return g


class PourPlanTest(unittest.TestCase):
    def test_stand_nie_ueber_einer_quelle(self):
        g = grid(6, 6, {(2, 2)})
        stands = p.stand_cells(g, (2, p.SRC_Y, 2))
        self.assertNotIn((2, 2), stands)                  # Deckel wird geöffnet -> kein Boden
        self.assertEqual(sorted(stands), [(1, 2), (2, 1), (2, 3), (3, 2)])

    def test_stand_braucht_festen_boden(self):
        g = grid(6, 6, {(2, 2)}, extra={(3, p.LID_Y, 2): "L0"})
        stands = p.stand_cells(g, (2, p.SRC_Y, 2))
        self.assertNotIn((3, 2), stands)

    def test_stollen_meidet_quellen_spalten(self):
        g = grid(8, 5, {(1, 2), (2, 2), (3, 2)})
        path = p.bfs(g, (7, 2), (0, 2))
        if path:                                          # Weg existiert nur ohne Quellen-Spalten
            for x, z in path:
                self.assertNotEqual(g[(x, p.SRC_Y, z)], "L0")
        # Reihe 2 ist durch Quellen blockiert -> Umweg über Nachbarzeile
        self.assertIsNotNone(path)

    def test_plan_dedupliziert_quellen(self):
        g = grid(6, 6, {(2, 2), (4, 4)})
        old, p.SHAPE = p.SHAPE, (0, p.FEET_Y, 0)          # Schacht in die synthetische Ecke legen
        try:
            chosen, corridor, digs = p.plan(g, need=2)
        finally:
            p.SHAPE = old
        self.assertEqual(len(chosen), 2)
        self.assertEqual(len({tuple(c["source"]) for c in chosen}), 2)
        self.assertEqual(len(digs), 2 * len(corridor))
        for c in chosen:
            self.assertNotEqual(g[tuple(c["source"])], g.get((c["stand"][0], p.SRC_Y, c["stand"][2])))


if __name__ == "__main__":
    unittest.main()
