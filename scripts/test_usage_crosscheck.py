"""Unit tests for the WEB-6 6b cost sums (no server, no browser)."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import usage_crosscheck as cc  # noqa: E402

NOW = datetime(2026, 12, 9, 12, 0, 0)


def line(task_id="t1", started="2026-12-09T09:00:00", usd=0.001, calls=5, **extra):
    record = {
        "schema": "aibrain.usage/1",
        "task_id": task_id,
        "task": '"Geh 2 Blöcke nach vorne"',
        "source": "command",
        "started": started,
        "duration_ms": 10_000,
        "outcome": "OK",
        "role": "lumberjack",
        "model": "deepseek-flash",
        "llm": {"calls": calls, "prompt": 20_000, "completion": 400, "cacheHit": 18_000, "usd": usd},
    }
    record.update(extra)
    return record


class ParseTest(unittest.TestCase):
    def test_clean_task_strips_the_json_quotes(self):
        self.assertEqual(cc.clean_task('"fäll 10 Bäume"'), "fäll 10 Bäume")
        self.assertEqual(cc.clean_task(None), "Aufgabe")

    def test_missing_price_stays_none(self):
        cost = cc.to_cost({"schema": "aibrain.usage/1", "llm": {"calls": 2}})
        self.assertIsNone(cost["usd"])
        self.assertIsNone(cc.to_cost({"schema": "aibrain.usage/1", "priced": False, "llm": {"usd": 0.5}})["usd"])


class BucketTest(unittest.TestCase):
    def test_unpriced_tasks_are_counted_not_dropped(self):
        costs = cc.task_costs([line("a"), line("b", usd=None, calls=1)])
        result = cc.bucket(costs)
        self.assertEqual(result["tasks"], 2)
        self.assertEqual(result["unpriced"], 1)
        self.assertAlmostEqual(result["usd"], 0.001)
        self.assertAlmostEqual(result["usdPerPlayHour"], 0.18)

    def test_empty_bucket_has_no_per_hour_rate(self):
        self.assertIsNone(cc.bucket([])["usdPerPlayHour"])

    def test_duplicate_task_counts_once_and_keeps_the_priced_line(self):
        costs = cc.task_costs([line("a", usd=None, calls=1), line("a")])
        self.assertEqual(len(costs), 1)
        self.assertAlmostEqual(costs[0]["usd"], 0.001)


class ReportTest(unittest.TestCase):
    def test_today_window_and_old_lines(self):
        records = [
            line("today", "2026-12-09T09:00:00"),
            line("yesterday", "2026-12-08T23:00:00"),
            line("old", "2026-11-20T09:00:00"),
        ]
        result = cc.report(records, NOW, 7)
        self.assertEqual(result["today"]["tasks"], 1)
        self.assertEqual(result["window"]["tasks"], 2)
        self.assertEqual(result["days"], 7)

    def test_days_are_clamped(self):
        self.assertEqual(cc.report([], NOW, 0)["days"], 1)
        self.assertEqual(cc.report([], NOW, 90)["days"], 30)

    def test_groups_by_model_role_and_source(self):
        result = cc.report([line("a"), line("b", role="farmer", model="deepseek-chat", source="skill")], NOW, 7)
        self.assertEqual(result["byModel"]["deepseek-flash"]["tasks"], 1)
        self.assertEqual(result["byRole"]["farmer"]["tasks"], 1)
        self.assertEqual(result["bySource"]["skill"]["tasks"], 1)
        self.assertTrue(result["price"]["configured"])

    def test_deviation_text(self):
        self.assertEqual(cc.deviation(110, 100), "+10.0 %")
        self.assertEqual(cc.deviation(90, 100), "-10.0 %")
        self.assertEqual(cc.deviation(5, None), "—")


if __name__ == "__main__":
    unittest.main()
