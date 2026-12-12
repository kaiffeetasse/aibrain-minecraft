#!/usr/bin/env python3
"""Tests für route_ground: Bodenhöhe, Stufen und Löcher ohne Server (F-066)."""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import route_ground  # noqa: E402


class FakeSession:
    """Eine Zelle ist entweder Luft, ersetzbar, Wasser oder fester Boden."""

    def __init__(self, solid=(), free=(), wet=(), loaded=True, canopy=()):
        self.solid = set(solid)
        self.free = set(free)
        self.wet = set(wet)
        self.loaded = loaded
        self.canopy = set(canopy)
        self.commands = []

    def cmd(self, command: str) -> str:
        self.commands.append(command)
        if command.startswith("forceload"):
            return "No force loaded chunks were found"
        parts = command.split()
        if parts[:3] != ["execute", "if", "block"]:
            return ""
        x, y, z = int(parts[3]), int(parts[4]), int(parts[5])
        block = parts[6]
        hit = "The game time is 1 tick(s)"
        if block == "minecraft:bedrock":
            return hit if self.loaded else ""
        if block == "minecraft:water":
            return hit if (x, y, z) in self.wet else ""
        if block == "#minecraft:replaceable":
            if (x, y, z) in self.solid or (x, y, z) in self.wet or (x, y, z) in self.canopy:
                return ""
            return hit
        if block in ("#minecraft:leaves", "#minecraft:logs"):
            return hit if (x, y, z) in self.canopy else ""
        return ""

    def close(self):
        pass


def world(heights: dict[tuple[int, int], int], wet=(), canopy=()) -> FakeSession:
    """``heights`` = Oberkante je Säule; alles darunter ist fest."""
    solid = set()
    for (x, z), top in heights.items():
        for y in range(top - 3, top):
            solid.add((x, y, z))
    return FakeSession(solid=solid, wet=set(wet), canopy=set(canopy))


class SurfaceTest(unittest.TestCase):
    def test_flat_ground_on_foot_level(self):
        session = world({(10, 10): 63})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("ok", 63))

    def test_one_block_up_is_a_step(self):
        session = world({(10, 10): 64})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("treppe", 64))

    def test_one_block_down(self):
        session = world({(10, 10): 62})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("tief", 62))

    def test_two_block_wall_is_not_walkable(self):
        session = world({(10, 10): 65})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("stufe2", 65))

    def test_plant_on_the_ground_is_passable(self):
        # Boden y62 (Oberkante 63), Farn in y63: ersetzbar, kein Hindernis.
        session = world({(10, 10): 63})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("ok", 63))

    def test_nothing_solid_is_a_hole(self):
        session = world({})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("loch", None))

    def test_water_cell_counts_as_bridge_level(self):
        session = world({(10, 10): 61}, wet={(10, 62, 10)})
        self.assertEqual(route_ground.surface(session, 10, 10, 62), ("wasser", 63))

    def test_canopy_is_not_ground(self):
        # Dschungeldach y68…70 über echtem Boden y62 (Oberkante 63), Messfenster --up 8.
        leaves = {(10, 68, 10), (10, 69, 10), (10, 70, 10)}
        session = world({(10, 10): 63}, canopy=leaves)
        # Ohne --canopy liest das Dach als „Boden" → Phantom-Stufe 71.
        self.assertEqual(route_ground.surface(session, 10, 10, 62, up=8), ("stufe2", 71))
        kind, level, skipped = route_ground.surface_detail(session, 10, 10, 62, up=8, canopy=True)
        self.assertEqual((kind, level), ("ok", 63))
        self.assertEqual(skipped, 3)

    def test_trunk_cell_is_not_ground_either(self):
        session = world({(10, 10): 63}, canopy={(10, 70, 10)})   # Stamm über dem Boden
        self.assertEqual(route_ground.surface_detail(session, 10, 10, 62, up=8, canopy=True),
                         ("ok", 63, 1))


class CheckTest(unittest.TestCase):
    def test_flat_route_is_green(self):
        heights = {(x, 10): 63 for x in range(10, 14)}
        session = world(heights)
        data = route_ground.check(session, [(10, 10), (13, 10)], 62)
        self.assertEqual(data["holes"], [])
        self.assertEqual(data["steps"], [])
        self.assertEqual(data["counts"], {"ok": 4})

    def test_two_block_rise_is_reported_with_coordinates(self):
        heights = {(x, 10): 63 for x in range(10, 13)}
        heights[(13, 10)] = 65
        session = world(heights)
        data = route_ground.check(session, [(10, 10), (13, 10)], 62)
        self.assertEqual(len(data["steps"]), 1)
        self.assertEqual(data["steps"][0]["from"], [12, 10])
        self.assertEqual(data["steps"][0]["delta"], 2)
        self.assertIn("stufe2", data["counts"])

    def test_drop_within_max_drop_is_allowed_and_deeper_is_a_hole(self):
        # Geh-Level 63 -> 61 ist ein Fall von 2: innerhalb MAX_DROP 4, keine Mängel.
        session = world({(10, 10): 63, (11, 10): 61})
        data = route_ground.check(session, [(10, 10), (11, 10)], 62)
        self.assertEqual(data["steps"], [])
        self.assertEqual(data["holes"], [])
        # Tiefer als das Messfenster (foot-2) ist kein Sturz mehr, sondern ein Loch.
        session = world({(10, 10): 63, (11, 10): 58})
        data = route_ground.check(session, [(10, 10), (11, 10)], 62)
        self.assertEqual([c["kind"] for c in data["holes"]], ["loch"])

    def test_unloaded_chunk_is_no_proof(self):
        session = world({(10, 10): 63},)
        session.loaded = False
        data = route_ground.check(session, [(10, 10), (11, 10)], 62)
        self.assertEqual(data["unloaded"], 1)

    def test_high_relief_needs_the_up_window(self):
        # F-075: Bodenblock y68 (= Geh-Level 69) liegt 6 Blöcke über der Gehebene.
        # Das Standardfenster (foot+2) sieht ihn nicht und meldet „loch".
        # Achtung: ``world({..: N})`` baut die Blöcke N−3…N−1, d. h. N **ist** das
        # Geh-Level. Der alte Testwert 68 erwartete Level 69 — er war seit dem
        # F-075-Fix rot (12.12. 14:40 gemessen, LEARNINGS).
        session = world({(10, 10): 69})
        kind, level = route_ground.surface(session, 10, 10, 62)
        self.assertEqual((kind, level), ("loch", None))
        kind, level = route_ground.surface(session, 10, 10, 62, 8)
        self.assertEqual(level, 69)
        self.assertEqual(kind, "stufe2")
        # Auch check() nimmt das Fenster an (Default bleibt 2 = altes Verhalten).
        data = route_ground.check(session, [(10, 10)], 62, 8)
        self.assertEqual(data["counts"], {"stufe2": 1})


if __name__ == "__main__":
    unittest.main()
