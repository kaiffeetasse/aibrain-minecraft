"""Unit tests for the BIZ-1 AC5 ledger join (no server, no browser)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import usage_reconcile as rec  # noqa: E402


def web(usage_id, phase, **extra):
    line = {"schema": "aibrain.usage-web/1", "id": usage_id, "phase": phase, "account": "local",
           "tier": "free", "source": "task", "task": "go", "at": "2026-12-09T01:40:01Z"}
    line.update(extra)
    return line


def tele(task_id, duration_ms=11563, outcome="OK", usd=0.0016, calls=4):
    return {"schema": "aibrain.usage/1", "task_id": task_id, "duration_ms": duration_ms,
            "outcome": outcome, "llm": {"calls": calls, "usd": usd}}


class ReconcileTest(unittest.TestCase):
    def test_exact_join_counts_cost_per_account(self):
        result = rec.reconcile(
            [web("u1", "start"), web("u1", "finish", taskId="t1", durationMs=11563)],
            [tele("t1")],
        )
        self.assertEqual([], result["problems"])
        self.assertEqual(1, result["matched"])
        self.assertEqual(1, result["accounts"]["local"]["starts"])
        self.assertEqual(4, result["accounts"]["local"]["llmCalls"])
        self.assertAlmostEqual(0.0016, result["accounts"]["local"]["usd"])
        self.assertAlmostEqual(11.563, result["accounts"]["local"]["seconds"], places=3)

    def test_finish_with_foreign_task_id_fails(self):
        result = rec.reconcile(
            [web("u1", "start"), web("u1", "finish", taskId="t-x", durationMs=1000)],
            [tele("t1")],
        )
        kinds = [problem["kind"] for problem in result["problems"]]
        self.assertIn("task_id_not_in_telemetry", kinds)

    def test_open_start_fails(self):
        result = rec.reconcile([web("u1", "start")], [])
        self.assertIn("start_without_finish", [problem["kind"] for problem in result["problems"]])
        self.assertEqual(1, result["accounts"]["local"]["open"])

    def test_duration_mismatch_fails_but_small_drift_is_ok(self):
        result = rec.reconcile(
            [web("u1", "start"), web("u1", "finish", taskId="t1", durationMs=8000)],
            [tele("t1", duration_ms=11563)],
        )
        self.assertIn("duration_mismatch", [problem["kind"] for problem in result["problems"]])
        ok = rec.reconcile(
            [web("u1", "start"), web("u1", "finish", taskId="t1", durationMs=10500)],
            [tele("t1", duration_ms=11563)],
        )
        self.assertEqual([], ok["problems"])

    def test_legacy_finish_without_task_id_is_reported_not_failed(self):
        result = rec.reconcile([web("u0", "start"), web("u0", "finish", durationMs=74)], [])
        self.assertEqual([], result["problems"])
        self.assertEqual(1, result["accounts"]["local"]["legacy"])

    def test_cli_exit_codes(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ledger.jsonl").write_text(
                json.dumps(web("u1", "start")) + "\n"
                + json.dumps(web("u1", "finish", taskId="t1", durationMs=11563)) + "\n",
                encoding="utf-8",
            )
            (root / "telemetry.jsonl").write_text(json.dumps(tele("t1")) + "\n", encoding="utf-8")
            self.assertEqual(0, rec.main(["--ledger", str(root / "ledger.jsonl"),
                                          "--telemetry", str(root / "telemetry.jsonl")]))
            (root / "telemetry.jsonl").write_text("", encoding="utf-8")
            self.assertEqual(1, rec.main(["--ledger", str(root / "ledger.jsonl"),
                                          "--telemetry", str(root / "telemetry.jsonl")]))


if __name__ == "__main__":
    unittest.main()
