#!/usr/bin/env python3
"""Tests fuer scripts/portal_access.py (reine Zellenrechnung, ohne Welt)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portal_access as pa  # noqa: E402


class PlanTest(unittest.TestCase):
    def test_shaft_is_two_high_and_zigzag(self):
        cells = pa.shaft_cells()
        levels = pa.SHAFT_Y_TOP - pa.SHAFT_Y_BOTTOM + 1
        self.assertEqual(len(cells), levels * 2)
        self.assertEqual({z for _, _, z in cells}, {-493, -494})
        for level, y in enumerate(range(pa.SHAFT_Y_TOP, pa.SHAFT_Y_BOTTOM - 1, -1)):
            x, z = pa.SHAFT_QUAD[level % 4]
            self.assertIn((x, y, z), cells, f"Fusszelle y={y} fehlt")
            self.assertIn((x, y + 1, z), cells, f"Kopfzelle y={y + 1} fehlt")
            if level:
                px, pz = pa.SHAFT_QUAD[(level - 1) % 4]
                self.assertEqual(abs(px - x) + abs(pz - z), 1, "Stufen muessen benachbart sein")
        self.assertEqual(len({c[1] for c in cells if (c[0], c[1] + 1, c[2]) not in cells}), levels,
                         "genau eine Fusszelle je y")

    def test_corridor_reaches_stash(self):
        cells = pa.corridor_cells()
        xs = {x for x, _, _ in cells}
        self.assertEqual(min(xs), 641, "Gang endet am Aufstellraum (x640+), F-088")
        self.assertEqual(max(xs), 649, "Gang muss am Schachtfuss 649 anfangen")
        self.assertEqual({y for _, y, _ in cells}, {-54, -53})
        self.assertEqual({z for _, _, z in cells}, {-492})
        self.assertEqual(min(x for x, _, _ in pa.niche_cells()), 640)
        self.assertEqual(pa.STAND_CELL[0], pa.NICHE_PLANE + pa.NICHE_DEPTH - 1)
        self.assertEqual(pa.PLUG_CELLS, (), "kein Pfropfen bei depth>=2 (F-088)")

    def test_niche_is_4x5_three_deep(self):
        cells = pa.niche_cells()
        self.assertEqual(len(cells), 60)
        self.assertEqual({x for x, _, _ in cells}, {640, 641, 642})
        self.assertEqual({y for _, y, _ in cells}, set(range(-54, -49)))
        self.assertEqual({z for _, _, z in cells}, {-493, -492, -491, -490})
        self.assertIn(pa.STAND_CELL, set(cells), "Standzelle liegt im Aufstellraum")
        self.assertNotIn((639, -54, -493), set(cells), "Ruecken x639 bleibt Fels")

    def test_plan_deduplicates_and_orders(self):
        p = pa.plan()
        self.assertEqual(len(p["order"]), len({tuple(c) for c in p["order"]}))
        self.assertEqual(p["total"], len(p["order"]))
        self.assertEqual(p["order"][0][1], pa.SHAFT_Y_TOP, "Schacht zuerst")
        self.assertEqual(p["order"][-1][0], pa.STAND_CELL[0], "Stand/Aufstellraum zuletzt")
        self.assertEqual(p["sections"]["nische"]["count"], 60)
        self.assertEqual(p["stand"], list(pa.STAND_CELL))
        # Auflagen sind eigene Zellen: keine Grabzelle ist zugleich Auflage
        self.assertEqual({tuple(c) for c in p["order"]} & {tuple(s) for s in p["supports"]}, set())
        # Ruecken der Molde (x639) ist Fels und wird geprueft, nicht gegraben
        self.assertTrue(all(x == 639 for x, _, _ in p["niche_back"]))
        self.assertEqual(len(p["niche_back"]), 20)


class AirTest(unittest.TestCase):
    def test_foot_air_is_expected_deep_air_is_a_hole(self):
        expected, unexpected = pa.split_air([[648, 29, -493], [648, 30, -493], [650, 9, -493],
                                             [649, -22, -494]])
        self.assertEqual(len(expected), 2)
        self.assertEqual([c[1] for c in unexpected], [9, -22])


if __name__ == "__main__":
    unittest.main()
