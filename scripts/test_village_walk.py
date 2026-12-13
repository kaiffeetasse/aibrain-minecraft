#!/usr/bin/env python3
"""Tests fuer den Erfolgstest von scripts/village_walk.py (F-127).

Der alte Test war `state.path == 0 and not detail.startswith("goto")` — damit galt ein
Wegpunkt als erreicht, waehrend der Bot 82 Bloecke vor dem Ziel stand; am Ende meldete das
Skript trotzdem "Route durch". Jetzt entscheidet die echte Distanz zur Zellmitte, und ein
verfehlter Wegpunkt macht den Lauf rot.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import village_walk


class FakeClock:
    """Jeder time()-Aufruf springt 10 s weiter, damit ein Budget sicher ablaeuft."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 10.0
        return self.now


class WalkToTest(unittest.TestCase):
    def setUp(self) -> None:
        self.state = {"inGame": False}
        self.original = village_walk.call
        village_walk.call = self._call
        self.patch_functions(village_walk)

    def patch_functions(self, module) -> None:
        self.saved_sleep = module.time.sleep
        self.saved_time = module.time.time
        module.time.sleep = lambda _seconds: None
        module.time.time = FakeClock()

    def tearDown(self) -> None:
        village_walk.call = self.original
        village_walk.time.sleep = self.saved_sleep
        village_walk.time.time = self.saved_time

    def _call(self, port: int, path: str, timeout: float = 120.0) -> dict:
        if path.startswith("/goto"):
            return {"ok": True}
        return dict(self.state)

    def test_distance_to_uses_cell_center(self) -> None:
        horizontal, vertical = village_walk.distance_to((677.5, 64.0, -490.5), {"x": 677, "z": -491, "level": 64})
        self.assertAlmostEqual(horizontal, 0.0)
        self.assertAlmostEqual(vertical, 0.0)

    def test_path_zero_is_not_arrival(self) -> None:
        """Der F-127-Fall: path 0 + fremdes "arrived", aber 60 Bloecke in z entfernt."""
        self.state = {"inGame": True, "path": 0, "pos": [578.5, 65.0, -57.8],
                      "detail": "arrived at BlockPos{x=578, y=65, z=-58}"}
        moved, detail = village_walk.walk_to(18799, {"x": 576, "z": 0, "level": 65}, budget=20)
        self.assertFalse(moved)
        self.assertIn("Zeitbudget", detail)
        self.assertIn("58 Bloecke", detail)

    def test_real_arrival_passes(self) -> None:
        self.state = {"inGame": True, "path": 0, "pos": [677.5, 64.0, -490.6], "detail": "idle"}
        moved, detail = village_walk.walk_to(18799, {"x": 677, "z": -491, "level": 64}, budget=20)
        self.assertTrue(moved)
        self.assertIn("Abstand 0.1", detail)

    def test_neighbour_cell_counts_as_arrival(self) -> None:
        self.state = {"inGame": True, "path": 0, "pos": [678.4, 65.0, -490.9], "detail": "idle"}
        moved, _ = village_walk.walk_to(18799, {"x": 677, "z": -491, "level": 64}, budget=20)
        self.assertTrue(moved)

    def test_too_high_is_no_arrival(self) -> None:
        self.state = {"inGame": True, "path": 0, "pos": [677.5, 70.0, -490.5], "detail": "idle"}
        moved, detail = village_walk.walk_to(18799, {"x": 677, "z": -491, "level": 64}, budget=20)
        self.assertFalse(moved)
        self.assertIn("Abstand 0 Bloecke", detail)

    def test_no_path_fails_immediately(self) -> None:
        self.state = {"inGame": True, "path": 0, "pos": [578.5, 65.0, -57.8],
                      "detail": "no path to BlockPos{x=576, y=65, z=0}"}
        moved, detail = village_walk.walk_to(18799, {"x": 576, "z": 0, "level": 65}, budget=900)
        self.assertFalse(moved)
        self.assertTrue(detail.startswith("no path"))

    def run_main(self, cells: list[dict], extra: list[str] | None = None) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            route = Path(tmp) / "route.json"
            route.write_text(json.dumps({"cells": cells}))
            argv = sys.argv
            sys.argv = ["village_walk.py", "--route", str(route), "--budget", "20", *(extra or [])]
            try:
                return village_walk.main()
            finally:
                sys.argv = argv

    def test_missed_waypoint_is_not_route_durch(self) -> None:
        """Regression: ein verfehlter Wegpunkt darf am Ende nicht als "Route durch" gelten."""
        self.state = {"inGame": True, "path": 0, "pos": [578.5, 65.0, -57.8],
                      "detail": "no path to BlockPos{x=576, y=65, z=0}"}
        code = self.run_main([{"x": 576, "z": 0, "level": 65}, {"x": 576, "z": -1, "level": 65}], ["--stride", "1"])
        self.assertEqual(code, 3)

    def test_reached_waypoints_give_route_durch(self) -> None:
        self.state = {"inGame": True, "path": 0, "pos": [677.5, 64.0, -490.5], "detail": "idle"}
        code = self.run_main([{"x": 677, "z": -491, "level": 64}])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
