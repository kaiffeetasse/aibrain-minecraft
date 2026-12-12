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

    def test_standzelle_liegt_im_aufstellraum(self):
        """F-088: Stand (642) liegt im Aufstellraum, Molde x640, Rücken x639 Fels, kein Pfropfen mehr.

        Der alte Test (F-056/F-080) prüfte die 1-tiefe Nische mit Pfropfen bei x640 — die ist
        seit der 3-Ebenen-Entscheidung falsch und war bis 12.12. 18:47 rot (F-089).
        """
        import portal_access
        import portal_site

        carve = {tuple(c) for c in portal_access.niche_cells()}
        stand = portal_access.STAND_CELL
        self.assertEqual(stand, (642, p.FEET_Y, -492))
        # Beide Pläne müssen dieselbe Standzelle nennen (F-080-Klasse: zwei Pläne, eine Zelle).
        plan = portal_site.pour_plan("x", portal_access.NICHE_PLANE,
                                     portal_access.NICHE_Z0, portal_access.NICHE_Y0)
        self.assertEqual(tuple(plan["stand"]), stand)
        self.assertEqual({tuple(c) for c in plan["carve"]}, carve)
        # Stand und Molde sind ausgehöhlt, der Rücken bleibt Fels, es gibt keinen Pfropfen.
        self.assertIn((642, p.FEET_Y, -492), carve)
        self.assertIn((640, p.FEET_Y, -492), carve)
        self.assertNotIn((639, p.FEET_Y, -492), carve)
        self.assertEqual(portal_access.PLUG_CELLS, ())
        self.assertEqual(plan["plug"], [])
        # Der Gang endet vor der Molde, damit er die Rahmenebene nicht aushöhlt.
        corridor = {tuple(c) for c in portal_access.corridor_cells()}
        self.assertIn((641, p.FEET_Y, -492), corridor)
        self.assertNotIn((640, p.FEET_Y, -492), corridor)
        # Reichweite je Rahmenzelle bleibt unter der 4,4-Grenze aus F-047.
        self.assertEqual(len(plan["steps"]), 14)
        self.assertLessEqual(max(s["reach"] for s in plan["steps"]), 4.4)


if __name__ == "__main__":
    unittest.main()
