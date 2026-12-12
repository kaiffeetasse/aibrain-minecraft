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

    def test_house_fits_into_a_time_budget_of_ten_minutes(self):
        # 637 Zellen: mit dem alten 0,72-Faktor 459 s, mit dem konservativen
        # Default 1,2 (F-087) 764 s. Der Default verspricht das Haus also NICHT
        # mehr in 600 s — die Stichprobe des Laufs entscheidet mit der echten Rate.
        self.assertEqual(task_review.COST_SECONDS, 1.2)
        self.assertEqual(task_review.budget_cells(600, task_review.COST_SECONDS), 500)
        self.assertLess(task_review.budget_cells(600, task_review.COST_SECONDS), 637)


class RateSampleTest(unittest.TestCase):
    """F-087: die Rate wird je Lauf an ≤10 echten Zellen gemessen, nicht geraten."""

    def test_sample_rate_counts_seconds_per_cell(self):
        ticks = iter([100.0, 107.2])  # 6 Zellen in 7,2 s
        clock = lambda: next(ticks)
        rate, cells, seconds = task_review.sample_rate(
            [(0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 0, 0), (5, 0, 0)],
            lambda pos: None, clock=clock)
        self.assertEqual(cells, 6)
        self.assertAlmostEqual(seconds, 7.2)
        self.assertAlmostEqual(rate, 1.2)

    def test_empty_sample_falls_back_to_the_conservative_default(self):
        rate, cells, seconds = task_review.sample_rate([], lambda pos: None)
        self.assertEqual((rate, cells, seconds), (task_review.COST_SECONDS, 0, 0.0))

    def test_measured_rate_is_clamped_to_a_plausible_band(self):
        self.assertEqual(task_review.clamp_rate(0.001), task_review.MIN_COST_SECONDS)
        self.assertEqual(task_review.clamp_rate(60.0), task_review.MAX_COST_SECONDS)
        self.assertAlmostEqual(task_review.clamp_rate(1.21), 1.21)

    def test_sample_positions_stay_inside_the_box_and_are_limited(self):
        box = [674, 63, -494, 680, 67, -488]
        cells = task_review.sample_positions(box, 6)
        self.assertEqual(len(cells), 6)
        self.assertEqual(len(set(cells)), 6)
        for x, y, z in cells:
            self.assertTrue(674 <= x <= 680 and 63 <= y <= 67 and -494 <= z <= -488)
        self.assertEqual(task_review.sample_positions(box, 0), [])

    def test_budget_uses_the_measured_rate_and_pays_for_the_sample(self):
        # 400 s Budget, 16 s Stichprobe, gemessen 0,72 s/Zelle ⇒ 533 Zellen
        self.assertEqual(task_review.budget_cells(400, 0.72, 16), 533)
        # derselbe Lauf mit gemessenen 1,21 s/Zelle ⇒ 317 Zellen (Haus-Review 490 passt nicht)
        self.assertEqual(task_review.budget_cells(400, 1.21, 16), 317)
        self.assertGreaterEqual(task_review.budget_cells(5, 1.2), 1)


class YWindowTest(unittest.TestCase):
    """F-086: die y-Ebenen sind der Kostentreiber, also eine Stellschraube."""

    def test_defaults_reproduce_the_old_window(self):
        # alt: ry = y1-2, ry2 = min(y1+14, y2+6) → Haus 63…67 ⇒ 61…73
        self.assertEqual(task_review.y_window(63, 67), (61, 73, False))

    def test_smaller_above_saves_levels(self):
        ry, ry2, clipped = task_review.y_window(63, 67, below=2, above=3)
        self.assertEqual((ry, ry2, ry2 - ry + 1), (61, 70, 10))
        self.assertFalse(clipped)
        # 7×10×7 = 490 Zellen bei pad 0, also 147 weniger als 637 (≈106 s)
        self.assertEqual(7 * 10 * 7, 490)

    def test_smaller_y_window_can_buy_a_radius(self):
        # Die eigentliche Beschwerde aus F-086: mit 10 Ebenen passt Umkreis 1
        # ins Budget, mit 13 Ebenen nicht (1200 s Budget: 637 passt knapp, 810
        # passt mit pad 1 nur bei flacherem Fenster).
        budget = task_review.budget_cells(1200, task_review.COST_SECONDS)  # 1000 Zellen
        ry, ry2, _ = task_review.y_window(63, 67, below=2, above=3)
        pad_old, _, _, _, cells_old, _ = task_review.plan_raster(
            674, -494, 680, -488, 61, 73, 10, budget)
        pad_new, _, _, _, cells_new, _ = task_review.plan_raster(
            674, -494, 680, -488, ry, ry2, 10, budget)
        self.assertEqual(pad_old, 0)
        self.assertEqual((pad_new, cells_new), (1, 9 * 9 * 10))
        self.assertLessEqual(cells_new, budget)

    def test_negative_flags_are_clamped(self):
        self.assertEqual(task_review.y_window(63, 67, below=-5, above=-1), (63, 67, False))

    def test_absurd_above_is_capped_and_reported(self):
        ry, ry2, clipped = task_review.y_window(63, 67, above=100)
        self.assertTrue(clipped)
        self.assertEqual(ry2 - ry + 1, 32)


class BoxViewTest(unittest.TestCase):
    """Ein Raster, beide Prüfungen: der Bau-Ausschnitt kommt aus dem Umgebungs-Raster."""

    def raster(self):
        # 3×3×3-Raster, jede Zelle trägt ihren Index als Palettennamen
        palette = [f"b{i}" for i in range(27)]
        grid = [[[dy * 9 + dz * 3 + dx for dx in range(3)] for dz in range(3)] for dy in range(3)]
        return {"x0": 100, "y0": 60, "z0": -50, "w": 3, "h": 3, "d": 3,
                "palette": palette, "grid": grid, "unknown": [[101, 61, -49], [999, 61, -49]]}

    def test_box_view_slices_the_box_out_of_the_raster(self):
        view = task_review.box_view(self.raster(), [101, 61, -49, 102, 62, -48])
        self.assertIsNotNone(view)
        self.assertEqual((view["w"], view["h"], view["d"]), (2, 2, 2))
        self.assertEqual((view["x0"], view["y0"], view["z0"]), (101, 61, -49))
        # 101/61/-49 ist Rasterzelle dy=1, dz=1, dx=1 ⇒ Index 13
        self.assertEqual(view["grid"][0][0][0], 13)
        self.assertEqual(view["unknown"], [[101, 61, -49]])

    def test_box_view_refuses_when_the_box_is_not_contained(self):
        self.assertIsNone(task_review.box_view(self.raster(), [99, 61, -49, 102, 62, -48]))
        self.assertIsNone(task_review.box_view(self.raster(), [101, 61, -49, 102, 70, -48]))


if __name__ == "__main__":
    unittest.main()
