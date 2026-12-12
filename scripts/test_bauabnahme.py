#!/usr/bin/env python3
"""Tests für bauabnahme.load_rcon (Abnahme ohne Client, F-055/F-048)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bauabnahme  # noqa: E402
import block_probe  # noqa: E402


class FakeSession:
    def __init__(self, *args, **kwargs):
        self.commands = []
        self.closed = False

    def cmd(self, command):
        self.commands.append(command)
        return "ok"

    def close(self):
        self.closed = True


def fake_identify(layout):
    def identify(session, pos):
        name = layout.get(tuple(pos))
        return {"pos": list(pos), "id": name, "family": None, "uncertain": name is None}
    return identify


class LoadRconTest(unittest.TestCase):
    def setUp(self):
        self._session = block_probe.Session
        self._identify = block_probe.identify
        block_probe.Session = FakeSession

    def tearDown(self):
        block_probe.Session = self._session
        block_probe.identify = self._identify

    def test_grid_matches_box_order_and_palette_is_deduplicated(self):
        layout = {(5, 7, 9): "air", (6, 7, 9): "jungle_planks", (7, 7, 9): "air"}
        block_probe.identify = fake_identify(layout)
        data = bauabnahme.load_rcon(5, 7, 9, 3, 1, 1, "host", 25575, "pw")
        world = bauabnahme.World(data)
        self.assertEqual((world.w, world.h, world.d), (3, 1, 1))
        self.assertEqual(world.at(0, 0, 0), "air")
        self.assertEqual(world.at(1, 0, 0), "jungle_planks")
        self.assertEqual(len(world.palette), 2)  # air + planks, kein dritter Eintrag
        self.assertEqual(world.unknown, [])

    def test_unnamed_cell_is_reported_not_silently_air(self):
        block_probe.identify = fake_identify({(5, 7, 9): "stone"})
        data = bauabnahme.load_rcon(5, 7, 9, 2, 1, 1, "host", 25575, "pw")
        world = bauabnahme.World(data)
        self.assertEqual(world.unknown, [[6, 7, 9]])
        self.assertEqual(world.at(1, 0, 0), "unbekannt")
        self.assertTrue(world.solid(1, 0, 0))

    def test_session_is_closed_even_when_probing_raises(self):
        def boom(session, pos):
            raise RuntimeError("RCON weg")
        block_probe.identify = boom
        created = []

        class TrackingSession(FakeSession):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                created.append(self)

        block_probe.Session = TrackingSession
        with self.assertRaises(RuntimeError):
            bauabnahme.load_rcon(5, 7, 9, 1, 1, 1, "host", 25575, "pw")
        self.assertTrue(created[0].closed)


if __name__ == "__main__":
    unittest.main()
