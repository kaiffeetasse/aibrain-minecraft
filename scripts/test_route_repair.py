#!/usr/bin/env python3
"""Tests für scripts/route_repair.py — nur die reine Planungslogik, kein RCON."""
import unittest

from route_repair import MAX_DOWN, MAX_UP, jumps, plan_detour


def flat(x0, x1, z0, z1, level=63):
    return {(x, z): level for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}


class PlanDetourTest(unittest.TestCase):
    def test_gerade_strecke_ohne_hindernis(self):
        levels = flat(0, 5, 0, 0)
        path = plan_detour(levels, (0, 0), (1, 0))
        self.assertEqual(path, [(0, 0), (1, 0)])

    def test_sprung_wird_umgangen(self):
        levels = flat(0, 5, 0, 2)
        levels[(1, 0)] = 65          # 1-Block-Säule (+2)
        path = plan_detour(levels, (0, 0), (1, 0))
        # Ziel ist unerreichbar (letzte Kante +2) -> kein Weg, kein Trick
        self.assertIsNone(path)
        path = plan_detour(levels, (0, 0), (2, 0))
        self.assertIsNotNone(path)
        deltas = []
        for a, b in zip(path, path[1:]):
            deltas.append(levels[b] - levels[a])
        self.assertTrue(all(d <= MAX_UP for d in deltas), deltas)
        self.assertNotIn((1, 0), path)

    def test_zwischenstufe_erlaubt_geraden_weg(self):
        levels = flat(0, 4, 0, 0)
        levels[(1, 0)] = 64
        levels[(2, 0)] = 65
        path = plan_detour(levels, (0, 0), (2, 0))
        self.assertEqual(path, [(0, 0), (1, 0), (2, 0)])

    def test_abstieg_bis_vier_bloecke_erlaubt(self):
        levels = flat(0, 3, 0, 0, level=67)
        levels[(1, 0)] = 63
        path = plan_detour(levels, (0, 0), (1, 0))
        self.assertEqual(path, [(0, 0), (1, 0)])
        self.assertEqual(levels[(1, 0)] - levels[(0, 0)], MAX_DOWN)

    def test_loch_wird_nicht_betreten(self):
        levels = flat(0, 4, 0, 2)
        levels[(1, 0)] = None
        path = plan_detour(levels, (0, 0), (2, 0))
        self.assertIsNotNone(path)
        self.assertNotIn((1, 0), path)

    def test_unbekannte_zelle_wird_nicht_geraten(self):
        levels = {(0, 0): 63, (1, 0): 63}
        path = plan_detour(levels, (0, 0), (1, 0))
        self.assertEqual(path, [(0, 0), (1, 0)])
        path = plan_detour(levels, (0, 0), (2, 0))   # (2,0) unbekannt
        self.assertIsNone(path)


class JumpsTest(unittest.TestCase):
    def test_findet_nur_echte_spruenge(self):
        chain = [(0, 0), (1, 0), (2, 0)]
        levels = {(0, 0): 63, (1, 0): 65, (2, 0): 63}
        self.assertEqual(jumps(chain, levels), [0])
        self.assertEqual(jumps(chain, {(0, 0): 63, (1, 0): 64, (2, 0): 63}), [])

    def test_loch_zaehlt_nicht_als_sprung(self):
        chain = [(0, 0), (1, 0)]
        self.assertEqual(jumps(chain, {(0, 0): 63, (1, 0): None}), [])
        self.assertEqual(jumps(chain, {(0, 0): 63}), [])


if __name__ == "__main__":
    unittest.main()
