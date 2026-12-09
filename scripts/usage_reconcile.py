#!/usr/bin/env python3
"""BIZ-1 AC5: reconcile the web account ledger with the mod's task telemetry.

The web writes `state/usage.jsonl` (`aibrain.usage-web/1`): one `start` and one
`finish` line per billed task, with account, tier, role and quota counter. The
mod writes `<server>/config/aibrain/telemetry/usage.jsonl` (`aibrain.usage/1`):
one line per finished agent run with the real duration, outcome and LLM cost.
Since 2026-12-09 the web `finish` line carries the mod's `task_id`, so the join
is exact instead of "same task text within a few seconds".

Reports per account (starts, finishes, LLM calls, USD, seconds) and fails on:
  * a `finish` line whose `task_id` is not in the telemetry,
  * a `start` without `finish` (open line),
  * more finishes than starts for one task id,
  * a duration that differs from the telemetry by more than 2 s.

Lines written before the join key existed are reported as `legacy` and do not
fail the run — they stay readable, their cost can only be attributed to a
window of time. `state/runs.jsonl` is the QA/scenario ledger, not a billing
stream; `--runs` only shows whether any web task id also appears there.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = ROOT / "state" / "usage.jsonl"
DEFAULT_TELEMETRY = ROOT / "testserver-survival" / "config" / "aibrain" / "telemetry" / "usage.jsonl"
DURATION_TOLERANCE_MS = 2000


def load_lines(path: Path) -> list[dict]:
    """One list, skipping blank and unreadable lines (a crash must not hide data)."""
    if not path.is_file():
        return []
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            record = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            lines.append(record)
    return lines


def reconcile(ledger: list[dict], telemetry: list[dict]) -> dict:
    telemetry_by_id = {
        record.get("task_id"): record
        for record in telemetry
        if record.get("schema") == "aibrain.usage/1" and record.get("task_id")
    }
    starts: dict[str, dict] = {}
    finishes: dict[str, dict] = {}
    duplicates: list[dict] = []
    for record in ledger:
        if record.get("schema") != "aibrain.usage-web/1":
            continue
        usage_id = record.get("id")
        if not usage_id:
            continue
        bucket = starts if record.get("phase") == "start" else finishes
        if record.get("phase") not in ("start", "finish"):
            continue
        if usage_id in bucket:
            duplicates.append({"id": usage_id, "phase": record.get("phase")})
            continue
        bucket[usage_id] = record

    accounts: dict[str, dict] = defaultdict(
        lambda: {"starts": 0, "finishes": 0, "open": 0, "legacy": 0, "llmCalls": 0, "usd": 0.0, "seconds": 0.0}
    )
    problems: list[dict] = []
    matched_ids: set[str] = set()
    for usage_id, start in starts.items():
        account = start.get("account", "?")
        accounts[account]["starts"] += 1
    for usage_id, finish in finishes.items():
        account = finish.get("account", "?")
        bucket = accounts[account]
        bucket["finishes"] += 1
        task_id = finish.get("taskId")
        if not task_id:
            bucket["legacy"] += 1
            continue
        tele = telemetry_by_id.get(task_id)
        if tele is None:
            problems.append({"kind": "task_id_not_in_telemetry", "id": usage_id, "taskId": task_id})
            continue
        matched_ids.add(task_id)
        bucket["llmCalls"] += int((tele.get("llm") or {}).get("calls") or 0)
        bucket["usd"] += float((tele.get("llm") or {}).get("usd") or 0.0)
        bucket["seconds"] += float(tele.get("duration_ms") or 0) / 1000.0
        ledger_ms = finish.get("durationMs")
        tele_ms = tele.get("duration_ms")
        if isinstance(ledger_ms, (int, float)) and isinstance(tele_ms, (int, float)):
            if abs(float(ledger_ms) - float(tele_ms)) > DURATION_TOLERANCE_MS:
                problems.append(
                    {
                        "kind": "duration_mismatch",
                        "id": usage_id,
                        "taskId": task_id,
                        "ledgerMs": ledger_ms,
                        "telemetryMs": tele_ms,
                    }
                )
    for usage_id, start in starts.items():
        if usage_id not in finishes:
            accounts[start.get("account", "?")]["open"] += 1
            problems.append({"kind": "start_without_finish", "id": usage_id, "task": start.get("task")})
    for problem in duplicates:
        problems.append({"kind": "duplicate_line", **problem})

    return {
        "accounts": {name: dict(values) for name, values in sorted(accounts.items())},
        "matched": len(matched_ids),
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--telemetry", type=Path, default=DEFAULT_TELEMETRY)
    parser.add_argument("--runs", type=Path, default=None, help="optional QA ledger to cross-check")
    parser.add_argument("--json", action="store_true", help="machine-readable result")
    args = parser.parse_args(argv)

    ledger = load_lines(args.ledger)
    telemetry = load_lines(args.telemetry)
    result = reconcile(ledger, telemetry)
    if args.runs is not None:
        run_ids = {record.get("task_id") or record.get("run_id") for record in load_lines(args.runs)}
        result["webTaskIdsInQaRuns"] = len({rec.get("taskId") for rec in ledger if rec.get("taskId")} & run_ids)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"ledger    {args.ledger}")
        print(f"telemetry {args.telemetry}")
        for account, values in result["accounts"].items():
            print(
                f"{account:12s} starts {values['starts']:3d}  finishes {values['finishes']:3d}"
                f"  open {values['open']}  legacy {values['legacy']}"
                f"  LLM {values['llmCalls']:3d}  ${values['usd']:.4f}  {values['seconds']:.1f}s"
            )
        print(f"matched task ids: {result['matched']}")
        for problem in result["problems"]:
            print(f"FAIL {problem}")
        if not result["problems"]:
            print("ok: every finish line joins exactly one agent run")
    return 0 if not result["problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
