#!/usr/bin/env python3
"""Tests fuer den Gang-Planer (scripts/lava_corridor.py) — ohne RCON."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lava_corridor as lc  # noqa: E402


def world(x=(-2, 8), y=(-60, -54), z=(-3, 3), solid=True):
    grid = {}
    for yy in range(y[0], y[1] + 1):
        for xx in range(x[0], x[1] + 1):
            for zz in range(z[0], z[1] + 1):
                grid[(xx, yy, zz)] = "solid" if solid else "air"
    return grid


def carve(grid, cells, kind="air"):
    for c in cells:
        grid[c] = kind


class PlanTest(unittest.TestCase):
    def test_air_corridor_needs_no_digging(self):
        grid = world()
        path = [(0, -57, 0), (1, -57, 0), (2, -57, 0)]
        for c in path:
            carve(grid, [c, (c[0], c[1] + 1, c[2])])
        result = lc.plan(grid, {(4, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["dig"], [])
        self.assertEqual(result["route"][0], (0, -57, 0))
        self.assertEqual(result["stand"], (2, -57, 0))

    def test_thick_wall_is_dug_feet_and_head(self):
        grid = world()
        # Gang bis x=2, Wand x=3..5, dahinter Standplatz an der Quelle
        for x in (1, 2):
            carve(grid, [(x, -57, 0), (x, -56, 0)])
        carve(grid, [(0, -57, 0), (0, -56, 0)])
        result = lc.plan(grid, {(8, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertTrue(result["ok"], result)
        # Genau die Zellen, die auf der Route liegen, werden geschnitten
        for cell in result["dig"]:
            self.assertEqual(grid[cell], "solid")
        self.assertIn((3, -57, 0), result["dig"])
        self.assertIn((3, -56, 0), result["dig"])
        self.assertIn((5, -57, 0), result["dig"])
        self.assertEqual(result["stand"], (6, -57, 0))
        self.assertTrue(result["stand_carved"])  # Standplatz muss geschnitten werden

    def test_no_dig_cell_touches_lava(self):
        """Lava unter dem Boden ist erlaubt, aber keine Grab-Zelle darf sie beruehren."""
        grid = world(z=(0, 0))
        for x in (1, 2):
            carve(grid, [(x, -57, 0), (x, -56, 0)])
        carve(grid, [(0, -57, 0), (0, -56, 0)])
        grid[(3, -58, 0)] = "lava"  # Pocket direkt unter der Wandzelle
        result = lc.plan(grid, {(8, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertTrue(result["ok"], result)
        for cx, cy, cz in result["dig"]:
            for dx, dy, dz in lc.NEIGHBOURS6:
                self.assertNotIn(grid.get((cx + dx, cy + dy, cz + dz)), ("lava", "water"))

    def test_fluid_feet_cell_is_never_used(self):
        grid = world(z=(0, 0))
        for x in (1, 2):
            carve(grid, [(x, -57, 0), (x, -56, 0)])
        carve(grid, [(0, -57, 0), (0, -56, 0)])
        carve(grid, [(3, -57, 0), (3, -56, 0)], "lava")
        result = lc.plan(grid, {(8, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertFalse(result["ok"])

    def test_missing_support_stops_the_route(self):
        grid = world(z=(0, 0))
        for x in (0, 1, 2):
            carve(grid, [(x, -57, 0), (x, -56, 0)])
        grid[(2, -58, 0)] = "air"  # Loch unter der Wegzelle
        result = lc.plan(grid, {(2, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=1)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["stand"], (1, -57, 0))  # bleibt vor dem Loch
        for c in result["route"]:
            self.assertEqual(grid[(c[0], c[1] - 1, c[2])], "solid")

    def test_stand_floor_required(self):
        grid = world(solid=False)
        for c in grid:
            grid[c] = "air"
        result = lc.plan(grid, {(4, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertFalse(result["ok"])  # kein fester Boden -> kein Standplatz

    def test_reach_limit_respected(self):
        grid = world()
        for x in range(0, 4):
            carve(grid, [(x, -57, 0), (x, -56, 0)])
        result = lc.plan(grid, {(20, -57, 0)}, [(0, -57, 0)], goal_y=-57, reach=2)
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
