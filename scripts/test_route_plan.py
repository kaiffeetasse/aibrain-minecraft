"""Tests für route_plan.py — Plan aus Masken (F-064)."""
import json
import os
import tempfile
import unittest

import route_plan


def grid_from(rows, wet="#"):
    """rows: Liste von Strings, '~' = Wasser, '#'=trocken."""
    g = {}
    for z, row in enumerate(rows):
        for x, ch in enumerate(row):
            g[(x, z)] = ch == "~"
    return g


class PlanTest(unittest.TestCase):
    def test_gerade_linie_trocken(self):
        g = grid_from(["###", "###"])
        path = route_plan.plan(g, (0, 0), (2, 0))
        self.assertEqual(path, [(0, 0), (1, 0), (2, 0)])
        self.assertEqual(route_plan.wet_cells(path, g), [])

    def test_wasser_wird_zur_bruecke_wenn_umweg_teurer(self):
        # Spalte x=1 ist Wasser; breites Wasser ⇒ Brücke billiger als weiter Umweg
        g = grid_from(["#~#########",
                       "#~#########",
                       "#~#########"])
        path = route_plan.plan(g, (0, 1), (10, 1), water_cost=2) or []
        self.assertTrue(path)
        self.assertEqual(len(route_plan.wet_cells(path, g)), 1)

    def test_umweg_gewinnt_bei_hohen_wasserkosten(self):
        g = grid_from(["#####",
                       "#~~~#",
                       "#####"])
        path = route_plan.plan(g, (0, 1), (4, 1), water_cost=100) or []
        self.assertTrue(path)
        self.assertEqual(route_plan.wet_cells(path, g), [])
        self.assertEqual(len(path), 7)  # hoch, rüber, runter

    def test_unerreichbar_ist_none(self):
        # Wasser ist immer passierbar (Brücke), nur fehlende Zellen trennen
        g = {(0, 0): False, (1, 0): False, (2, 1): False}
        self.assertIsNone(route_plan.plan(g, (0, 0), (2, 1), water_cost=1))

    def test_start_ausserhalb_der_maske_ist_fehler(self):
        g = grid_from(["##"])
        with self.assertRaises(ValueError):
            route_plan.plan(g, (9, 9), (0, 0))

    def test_wendepunkte_kollabieren_geraden(self):
        path = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
        self.assertEqual(route_plan.turns(path), [(0, 0), (2, 0), (2, 2)])

    def test_schritt2_maske_wird_verbunden(self):
        # Fehler 12.12. 12:35: ±1-Nachbarn finden in einer Schritt-2-Maske keinen Nachbarn
        g = {(x, z): False for x in (608, 610, 612) for z in (-380, -378, -376)}
        path = route_plan.plan(g, (608, -380), (612, -376), water_cost=1) or []
        self.assertTrue(path)
        self.assertEqual((path[0], path[-1]), ((608, -380), (612, -376)))
        self.assertEqual(len(path), 5)
        self.assertEqual(route_plan.grid_steps(g), (2, 2))

    def test_merge_nass_gewinnt_und_none_faellt_raus(self):
        a = load_grid({(0, 0): False, (1, 0): None, (2, 0): False})
        b = load_grid({(1, 0): True, (2, 0): False})
        merged = route_plan.merge([a, b])
        self.assertIs(merged[(1, 0)], True)
        self.assertIs(merged[(2, 0)], False)
        self.assertIn((0, 0), merged)


def load_grid(cells):
    return {cell: wet for cell, wet in cells.items()}


class MaskIoTest(unittest.TestCase):
    def test_load_mask_liest_route_mask_format(self):
        data = {"y": 62, "levels": 1, "xs": [0, 1], "zs": [0], "water": {"0,0": True, "1,0": False},
                "wet": 1, "unknown": 0, "total": 2}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(data, fh)
            path = fh.name
        try:
            g = route_plan.load_mask(path)
            self.assertEqual(g, {(0, 0): True, (1, 0): False})
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
