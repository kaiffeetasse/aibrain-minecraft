#!/usr/bin/env python3
"""Unit tests for bridge_plan (F-064: which wet waypoint really needs a block).

No server needed: the probe function answers from a small column model.
The real defect this guards: `route_ground` calls a cell "wasser" as soon as
water appears in foot…foot+2 — `608/−363` has solid ground on y63 and water on
y64, so it must NOT become a bridge cell (F-069).
"""
from __future__ import annotations

import unittest

import bridge_plan as bp

FULL = "minecraft:cobblestone"


def column(*, water: tuple[int, ...] = (), vine: int | None = None,
           solid_below: bool = True, foot: int = 62, built: bool = False,
           rock: tuple[int, ...] | None = None):
    """probe_fn: Wasser auf den genannten y-Ebenen, Ranke optional, Fels darunter.

    ``rock`` überschreibt die Fels-Ebenen (Standard: nur ``foot-1``) — für
    Hänge, deren Boden eine Ebene höher liegt (z. B. `608/−363`, Boden y63).
    """
    cells = set(rock) if rock is not None else ({foot - 1} if solid_below else set())

    def probe(x: int, y: int, z: int, block: str):
        if block.startswith("minecraft:water"):
            level0 = "[level=0]" in block
            hit = y in water and (not level0 or y == min(water))
            return hit, ""
        if block == "minecraft:vine":
            return vine == y, ""
        if block == "minecraft:air":
            return y not in water and vine != y and y not in cells, ""
        if block == FULL:
            return built, ""
        if block == bp.PASSABLE:
            return y not in cells, ""
        raise AssertionError(f"unerwartetes Prädikat {block}")
    return probe


class ProfileTests(unittest.TestCase):
    def test_water_on_foot_level_is_a_bridge(self):
        p = bp.profile(column(water=(62,)), 606, -415, 62)
        self.assertEqual(p["kind"], "bruecke")
        self.assertEqual(p["set_y"], 62)
        self.assertTrue(p["source"])

    def test_water_only_above_the_feet_is_no_bridge(self):
        # 608/−363: Wasser auf y64, fester Boden auf y63 (F-069) — kein Block setzen.
        p = bp.profile(column(water=(64,), rock=(61, 62, 63)), 608, -363, 62)
        self.assertEqual(p["kind"], "wasser_ueber_kopf")
        self.assertEqual(p["waters"], [64])

    def test_vine_above_a_bridge_cell_must_be_mined_first(self):
        p = bp.profile(column(water=(62,), vine=63), 607, -404, 62)
        self.assertEqual(p["kind"], "bruecke")
        self.assertEqual(p["over"], "vine")

    def test_two_deep_water_is_one_bridge_without_solid_support(self):
        # 608/−401: Wasser auf y61 und y62 (F-070) — der Block hält sich selbst.
        p = bp.profile(column(water=(62,), solid_below=False), 608, -401, 62)
        self.assertEqual(p["kind"], "bruecke")
        self.assertFalse(p["support"])

    def test_water_above_an_air_foot_is_unclear(self):
        p = bp.profile(column(water=(64,), solid_below=False), 600, -400, 62)
        self.assertEqual(p["kind"], "unklar")

    def test_deep_water_is_still_one_bridge_block(self):
        p = bp.profile(column(water=(62, 63)), 608, -401, 62)
        self.assertEqual(p["kind"], "bruecke_tief")
        self.assertEqual(p["set_y"], 62)

    def test_stale_cell_without_water_is_reported(self):
        p = bp.profile(column(), 601, -401, 62)
        self.assertEqual(p["kind"], "kein_wasser")


class PlanTests(unittest.TestCase):
    def test_wet_cells_are_deduplicated_in_route_order(self):
        ground = {"cells": [{"x": 1, "z": 2, "kind": "wasser"},
                            {"x": 1, "z": 2, "kind": "wasser"},
                            {"x": 3, "z": 4, "kind": "ok"},
                            {"x": 5, "z": 6, "kind": "wasser"}]}
        self.assertEqual(bp.wet_cells(ground), [(1, 2), (5, 6)])

    def test_report_counts_only_real_bridges(self):
        probes = {
            (606, -415): column(water=(62,)),
            (608, -363): column(water=(64,), rock=(61, 62, 63)),
        }
        plans = [bp.profile(fn, x, z, 62) for (x, z), fn in probes.items()]
        data = bp.report(plans)
        self.assertEqual(data["bridges"], 1)
        self.assertEqual(data["unclear"], 0)
        self.assertEqual(len(data["steps"]), 1)
        self.assertEqual(data["steps"][0]["y"], 62)

    def test_verify_counts_against_the_plan_after_the_water_is_gone(self):
        # Der Plan ist die Wahrheit: ist die Zelle gesetzt, ist ihr Wasser weg
        # (kind „kein_wasser") — die Abnahme darf sie trotzdem nicht verlieren (F-077).
        steps = [{"x": 606, "y": 62, "z": -415, "block": "cobblestone", "vine_first": True},
                 {"x": 607, "y": 62, "z": -404, "block": "cobblestone", "vine_first": True}]
        none_built = lambda x, y, z, b: (False, "")  # noqa: E731
        self.assertEqual(bp.verify_steps(none_built, steps), 1)
        self.assertEqual(bp.verify_steps(column(water=(), built=True), steps), 0)
        # gemischt: eine Zelle fehlt ⇒ Exit 1, und die andere bleibt im Nenner
        one_built = lambda x, y, z, b: (x == 606, "")  # noqa: E731
        self.assertEqual(bp.verify_steps(one_built, steps), 1)


if __name__ == "__main__":
    unittest.main()
