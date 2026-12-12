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
        chosen, corridor, digs = p.plan(g, need=2, shaft=(0, p.FEET_Y, 0))   # Schacht in die Ecke legen
        self.assertEqual(len(chosen), 2)
        self.assertEqual(len({tuple(c["source"]) for c in chosen}), 2)
        self.assertEqual(len(digs), 2 * len(corridor))
        for c in chosen:
            self.assertNotEqual(g[tuple(c["source"])], g.get((c["stand"][0], p.SRC_Y, c["stand"][2])))

    def test_schachtfuss_kommt_aus_dem_anmarsch_plan(self):
        """F-059: Spirale liegt bei x647..648, der alte Wert 650 ist Fels."""
        import portal_access
        foot = p.shaft_foot()
        self.assertEqual(foot, (647, p.FEET_Y, -493))
        self.assertIn(foot, portal_access.shaft_cells())
        self.assertNotEqual(foot[0], 650)

    def test_standzelle_liegt_im_gang(self):
        """F-056/F-080: das Westende des Gangs (x641) ist die Standzelle, x640 ist Pfropfen."""
        import portal_access
        corridor = {(x, y, z) for x, y, z in portal_access.corridor_cells()}
        self.assertIn((641, p.FEET_Y, -492), corridor)
        self.assertIn((641, p.FEET_Y + 1, -492), corridor)
        self.assertNotIn((640, p.FEET_Y, -492), corridor)
        self.assertIn((640, p.FEET_Y, -492), set(portal_access.PLUG_CELLS))


if __name__ == "__main__":
    unittest.main()
