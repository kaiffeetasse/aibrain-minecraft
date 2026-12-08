#!/usr/bin/env python3
"""Validates the TOK-1 usage record shape against docs/schemas/usage.schema.json."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "docs" / "schemas" / "usage.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft7Validator(SCHEMA)


def full_record() -> dict:
    return {
        "schema": "aibrain.usage/1",
        "task_id": "20261207-101500-3f2a",
        "task": "hol 10 holz",
        "source": "bench",
        "variant": "A",
        "bench_id": "B1-wood-10",
        "rep": 2,
        "started": "2026-12-07T10:15:00",
        "ended": "2026-12-07T10:18:41",
        "duration_ms": 221000,
        "outcome": "OK",
        "detail": "10 logs in the inventory",
        "llm": {"calls": 14, "prompt": 151200, "completion": 2310, "cacheHit": 120000,
                "cacheMiss": 31200, "reasoning": 0, "usd": 0.0127, "latencyMs": 48100,
                "estimated": False},
        "by_phase": {"LOOP": {"calls": 14, "prompt": 151200, "completion": 2310,
                              "usd": 0.0127}},
        "decision": {"calls": 0, "input_tokens": 0, "usd": 0.0, "latencyMs": 0},
        "tool_calls": {"total": 14, "by_name": {"scan_blocks": 3, "move_to": 6, "finish": 1}},
        "skills": [],
        "interrupts": [],
        "model": "deepseek-chat",
        "commit": "b4e4f0f",
    }


class UsageSchemaTest(unittest.TestCase):
    def assert_valid(self, record: dict) -> None:
        errors = sorted(VALIDATOR.iter_errors(record), key=lambda error: list(error.path))
        self.assertEqual([], [f"{list(error.path)}: {error.message}" for error in errors])

    def assert_invalid(self, record: dict) -> None:
        self.assertTrue(list(VALIDATOR.iter_errors(record)), "record unexpectedly valid")

    def test_meter_record_is_valid(self):
        self.assert_valid(full_record())

    def test_minimal_failed_task_is_valid(self):
        record = full_record()
        for key in ("bench_id", "rep", "variant", "by_phase", "decision", "tool_calls",
                    "skills", "interrupts"):
            record.pop(key)
        record["source"] = "command"
        record["outcome"] = "FAIL"
        record["llm"] = {"calls": 0, "prompt": 0, "completion": 0, "usd": 0.0}
        self.assert_valid(record)

    def test_wrong_task_id_is_rejected(self):
        record = full_record()
        record["task_id"] = "not-a-task-id"
        self.assert_invalid(record)

    def test_missing_llm_totals_are_rejected(self):
        record = full_record()
        record["llm"].pop("usd")
        self.assert_invalid(record)

    def test_unknown_source_is_rejected(self):
        record = full_record()
        record["source"] = "telepathy"
        self.assert_invalid(record)


if __name__ == "__main__":
    unittest.main()
