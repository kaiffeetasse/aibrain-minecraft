#!/usr/bin/env python3
"""Tests für das Raster-Budget von task_review (F-084).

Der Fehler war: lag der Baukörper schon über `--max-cells`, lief der Lauf mit
Umkreis 0 und *mehr* Zellen als dem Budget weiter und meldete nur „Umkreis auf 0
reduziert" — also ein Budget, das nicht gehalten wurde. Hier wird nur die reine
Planungsfunktion geprüft (kein RCON, kein Client).
"""
from __future__ import annotations

import unittest

import task_review


class PlanRasterTest(unittest.TestCase):
    # Haus 674 63 -494 … 680 67 -488 → 7×7 Grundriss, y61…73 = 13 Ebenen
    BOX = (674, -494, 680, -488)
    RY, RY2 = 61, 73

    def plan(self, radius: int, budget: int | None):
        return task_review.plan_raster(*self.BOX, self.RY, self.RY2, radius, budget)

    def test_footprint_alone_over_budget_is_reported_instead_of_claimed(self):
        # 7×13×7 = 637 Zellen > 600: genau der Fall aus dem echten Lauf 12.12. 16:16
        pad, w, h, d, cells, over = self.plan(10, 600)
        self.assertEqual((pad, w, h, d, cells), (0, 7, 13, 7, 637))
        self.assertTrue(over, "Budget-Überschreitung muss gemeldet werden, nicht versteckt")

    def test_pad_shrinks_until_the_budget_fits(self):
        # 11×11×13 = 1573 passt, 13×13×13 = 2197 nicht
        pad, w, h, d, cells, over = self.plan(10, 2000)
        self.assertEqual(pad, 2)
        self.assertEqual((w, h, d, cells), (11, 13, 11, 1573))
        self.assertLessEqual(cells, 2000)
        self.assertFalse(over)

    def test_mod_path_keeps_the_requested_radius(self):
        pad, w, h, d, cells, over = self.plan(10, None)
        self.assertEqual((pad, w, h, d), (10, 27, 13, 27))
        self.assertFalse(over, "ohne RCON kostet das Raster nichts")

    def test_radius_is_capped_at_sixteen(self):
        pad, *_ = self.plan(40, None)
        self.assertEqual(pad, 16)

    def test_negative_pad_never_appears(self):
        for budget in (0, 1, 636, 637, 638):
            pad, _, _, _, cells, over = self.plan(10, budget)
            self.assertGreaterEqual(pad, 0)
            self.assertEqual(over, cells > budget)


if __name__ == "__main__":
    unittest.main()
