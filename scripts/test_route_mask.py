#!/usr/bin/env python3
"""Tests für route_mask: Ladetest (F-065) und Masken-/Routen-Auswertung ohne Server."""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import route_mask  # noqa: E402


class FakeSession:
    """Antwortet wie RCON: Treffer = „game time", sonst leer."""

    def __init__(self, wet=(), bedrock=True, chunks_loaded=True):
        self.wet = set(wet)
        self.bedrock = bedrock
        self.chunks_loaded = chunks_loaded
        self.commands = []

    def cmd(self, command: str) -> str:
        self.commands.append(command)
        parts = command.split()
        if parts[:3] != ["execute", "if", "block"]:
            return ""
        x, y, z = int(parts[3]), int(parts[4]), int(parts[5])
        block = parts[6]
        if block == "minecraft:bedrock":
            if not self.chunks_loaded:
                return ""
            return "The game time is 1 tick(s)" if self.bedrock else ""
        if block == "minecraft:water":
            return "The game time is 1 tick(s)" if (x, y, z) in self.wet else ""
        return ""

    def close(self):
        pass


class ChunkKeyTest(unittest.TestCase):
    def test_negative_coordinates_round_down(self):
        self.assertEqual(route_mask.chunk_key(0, 0), (0, 0))
        self.assertEqual(route_mask.chunk_key(15, -1), (0, -1))
        self.assertEqual(route_mask.chunk_key(16, -16), (1, -1))
        self.assertEqual(route_mask.chunk_key(-1, -17), (-1, -2))


class MaskTest(unittest.TestCase):
    def test_water_and_land_are_counted(self):
        session = FakeSession(wet={(600, 62, -400)})
        gone = route_mask.unloaded_chunks(session, [600, 602], [-400, -402])
        data = route_mask.mask(session, [600, 602], [-400, -402], 62, 1, gone)
        self.assertEqual(gone, set())
        self.assertEqual(data["wet"], 1)
        self.assertEqual(data["unknown"], 0)
        self.assertTrue(data["water"]["600,-400"])
        self.assertFalse(data["water"]["602,-402"])

    def test_unloaded_chunk_is_unknown_not_dry(self):
        """F-065: ohne Bedrock-Ladetest sah ein leerer Chunk wie „kein Wasser" aus."""
        session = FakeSession(chunks_loaded=False)
        gone = route_mask.unloaded_chunks(session, [600, 602], [-400, -402])
        data = route_mask.mask(session, [600, 602], [-400, -402], 62, 1, gone)
        self.assertEqual(data["unknown"], 4)
        self.assertEqual(data["wet"], 0)
        self.assertIsNone(data["water"]["600,-400"])

    def test_route_in_unloaded_chunk_is_an_error_not_dry(self):
        session = FakeSession(chunks_loaded=False)
        self.assertEqual(route_mask.check_route(session, [(672, -480), (660, -460)], 62, 4.0), 2)

    def test_route_sees_water_above_the_foot_level(self):
        """F-069: `608/−363` hat Wasser auf y64 (y63 fest) — y62/y63 allein war blind."""
        import contextlib
        import io

        session = FakeSession(wet={(608, 64, -363)})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = route_mask.check_route(session, [(608, -360), (608, -366)], 62, 1.0)
        out = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("1 nass", out)
        self.assertIn("davon 0 auf Fuß-/Kopfhöhe, 1 darüber", out)
        self.assertIn("Wasser bei 608/64/-363", out)

    def test_route_ignores_water_below_the_foot_level(self):
        session = FakeSession(wet={(608, 60, -363)})
        self.assertEqual(route_mask.check_route(session, [(608, -360), (608, -366)], 62, 1.0), 0)

    def test_mask_can_look_above_the_foot_level(self):
        session = FakeSession(wet={(608, 64, -363)})
        gone = route_mask.unloaded_chunks(session, [608], [-363])
        data = route_mask.mask(session, [608], [-363], 62, 1, gone, above=2)
        self.assertEqual(data["wet"], 1)
        self.assertEqual(data["wet_y"]["608,-363"], 64)



if __name__ == "__main__":
    unittest.main()
