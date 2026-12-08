#!/usr/bin/env python3
"""Unit tests for the TOK-1 benchmark helpers (no server, no RCON)."""
from __future__ import annotations

import unittest

import bench


class WilsonTest(unittest.TestCase):
    def test_reference_interval(self):
        share, low, high = bench.wilson(8, 10)
        self.assertAlmostEqual(0.8, share, places=6)
        self.assertAlmostEqual(0.4902, low, places=3)
        self.assertAlmostEqual(0.9433, high, places=3)

    def test_empty_and_perfect(self):
        self.assertEqual((0.0, 0.0, 0.0), bench.wilson(0, 0))
        share, low, high = bench.wilson(5, 5)
        self.assertEqual(1.0, share)
        self.assertAlmostEqual(1.0, high, places=6)
        self.assertGreater(low, 0.4)


class CheckTest(unittest.TestCase):
    def test_gained_counts_only_the_difference(self):
        rows = bench.evaluate_checks(
            [{"type": "gained", "item": "minecraft:torch", "min": 8}],
            {"before": {"minecraft:torch": 2}, "after": {"minecraft:torch": 10},
             "scores": {}, "alive": True})
        self.assertTrue(rows[0]["ok"])
        self.assertEqual("+8", rows[0]["detail"])

    def test_gained_shortfall_fails(self):
        rows = bench.evaluate_checks(
            [{"type": "gained", "item": "minecraft:sand", "min": 8}],
            {"before": {}, "after": {"minecraft:sand": 7}, "scores": {}, "alive": True})
        self.assertFalse(rows[0]["ok"])

    def test_log_tag_counts_the_whole_family(self):
        rows = bench.evaluate_checks(
            [{"type": "gained_tag", "tag": "#minecraft:logs", "min": 10}],
            {"before": {"minecraft:spruce_log": 1},
             "after": {"minecraft:spruce_log": 6, "minecraft:birch_log": 4,
                       "minecraft:stripped_oak_wood": 1},
             "scores": {}, "alive": True})
        self.assertTrue(rows[0]["ok"], rows[0])
        self.assertEqual("+10", rows[0]["detail"])

    def test_score_and_alive(self):
        rows = bench.evaluate_checks(
            [{"type": "score", "objective": "bench_zk", "min": 1}, {"type": "alive"}],
            {"before": {}, "after": {}, "scores": {"bench_zk": 1}, "alive": True})
        self.assertTrue(all(row["ok"] for row in rows))

    def test_bot_dead_fails_alive(self):
        rows = bench.evaluate_checks([{"type": "alive"}],
                                     {"before": {}, "after": {}, "scores": {}, "alive": False})
        self.assertFalse(rows[0]["ok"])


class InfraTest(unittest.TestCase):
    def test_no_api_key(self):
        self.assertEqual("no api key", bench.classify_infra("FAIL agent: no API key (set …)", True))

    def test_timeout(self):
        self.assertEqual("model request timed out", bench.classify_infra("FAIL agent: model request timed out", True))

    def test_connection_reset_is_infra(self):
        self.assertEqual("model connection reset",
                         bench.classify_infra("FAIL agent: model call failed: Connection reset", True))

    def test_provider_overload_is_infra(self):
        self.assertEqual("model overloaded (http 503)",
                         bench.classify_infra('FAIL agent: LLM HTTP 503: {"error":{"message":"Service is too busy"}}', True))

    def test_bot_offline(self):
        self.assertEqual("bot offline", bench.classify_infra("", False))

    def test_normal_failure_is_a_result(self):
        self.assertIsNone(bench.classify_infra("FAIL agent: step limit reached", True))


class StartAndStatsTest(unittest.TestCase):
    def test_pick_start_is_deterministic_and_rotates(self):
        starts = [[0, 100, 0], [10, 100, 0], [20, 100, 0]]
        first = bench.pick_start(starts, "B1-wood-10", 0, "A")
        self.assertEqual(first, bench.pick_start(starts, "B1-wood-10", 0, "A"))
        used = {tuple(bench.pick_start(starts, "B1-wood-10", rep, "A")) for rep in range(3)}
        self.assertGreater(len(used), 1)
        self.assertIn(first, starts)

    def test_median_and_iqr(self):
        median, iqr = bench.median_iqr([1, 2, 3, 4])
        self.assertAlmostEqual(2.5, median)
        self.assertAlmostEqual(1.5, iqr)
        self.assertEqual((0.0, 0.0), bench.median_iqr([]))

    def test_log_family_covers_spruce_and_stripped(self):
        self.assertIn("minecraft:spruce_log", bench.LOG_FAMILY)
        self.assertIn("minecraft:stripped_birch_wood", bench.LOG_FAMILY)
        self.assertIn("minecraft:crimson_stem", bench.LOG_FAMILY)


if __name__ == "__main__":
    unittest.main()
