#!/usr/bin/env python3
"""TOK-1 control sums: compare the server log with ``usage.jsonl``.

Every LLM call writes one ``LLM usage task=… phase=…`` line. The meter writes
one aggregate line per task. Both must agree exactly — a mismatch means the
counter lost a call or the file was written twice.

Usage:
  python3 scripts/usage_from_log.py                 # all tasks present in both
  python3 scripts/usage_from_log.py --last 5        # the five newest tasks
  python3 scripts/usage_from_log.py --reprice testserver-survival/config/aibrain.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import mcenv

LINE = re.compile(
    r"LLM usage task=(?P<task>\S+) phase=(?P<phase>\S+) model=(?P<model>\S+) "
    r"prompt=(?P<prompt>\d+) completion=(?P<completion>\d+) hit=(?P<hit>\d+) "
    r"miss=(?P<miss>\d+) reasoning=(?P<reasoning>\d+) ms=(?P<ms>\d+) usd=(?P<usd>[0-9.]+)")


def usage_path() -> Path:
    return mcenv.server_dir() / "config" / "aibrain" / "telemetry" / "usage.jsonl"


def log_totals(path: Path) -> dict[str, dict]:
    """Sum every LLM usage line per task id."""
    totals: dict[str, dict] = {}
    if not path.is_file():
        return totals
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = LINE.search(line)
        if not match:
            continue
        task = match.group("task")
        entry = totals.setdefault(task, {"calls": 0, "prompt": 0, "completion": 0,
                                         "cacheHit": 0, "cacheMiss": 0, "usd": 0.0})
        entry["calls"] += 1
        entry["prompt"] += int(match.group("prompt"))
        entry["completion"] += int(match.group("completion"))
        entry["cacheHit"] += int(match.group("hit"))
        entry["cacheMiss"] += int(match.group("miss"))
        entry["usd"] += float(match.group("usd"))
    return totals


def usage_records(path: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        records[record.get("task_id", "")] = record
    return records


def compare(log: dict[str, dict], usage: dict[str, dict], last: int | None) -> list[dict]:
    rows = []
    ordered = list(usage.items())
    if last is not None:
        ordered = ordered[-last:]
    for task_id, record in ordered:
        llm = record.get("llm", {})
        logged = log.get(task_id)
        if logged is None:
            rows.append({"task_id": task_id, "ok": False, "reason": "no log lines",
                         "record": record})
            continue
        ok = (logged["calls"] == llm.get("calls")
              and logged["prompt"] == llm.get("prompt")
              and logged["completion"] == llm.get("completion"))
        rows.append({"task_id": task_id, "ok": ok, "log": logged, "record": record,
                     "reason": "" if ok else "sum mismatch"})
    return rows


def price_from_config(path: Path) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    block = config.get("llm", {}).get("price")
    if not block:
        raise SystemExit(f"no llm.price in {path}")
    million = block.get("perMillion", {})
    return {"currency": block.get("currency", "USD"),
            "inputHit": float(million.get("inputHit", 0.0)),
            "inputMiss": float(million.get("inputMiss", 0.0)),
            "output": float(million.get("output", 0.0))}


def reprice(usage: dict[str, dict], price: dict) -> None:
    print(f"reprice with {price['currency']}: hit {price['inputHit']} / "
          f"miss {price['inputMiss']} / output {price['output']} per 1M tokens")
    print("| task_id | calls | tokens | old USD | new USD |")
    print("|---|---|---|---|---|")
    for task_id, record in usage.items():
        llm = record.get("llm", {})
        new = (llm.get("cacheHit", 0) * price["inputHit"]
               + llm.get("cacheMiss", 0) * price["inputMiss"]
               + llm.get("completion", 0) * price["output"]) / 1e6
        print(f"| {task_id} | {llm.get('calls', 0)} | "
              f"{llm.get('prompt', 0) + llm.get('completion', 0)} | "
              f"{llm.get('usd', 0.0):.6f} | {new:.6f} |")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--last", type=int, default=None)
    parser.add_argument("--log", default=None)
    parser.add_argument("--usage", default=None)
    parser.add_argument("--reprice", default=None)
    args = parser.parse_args()

    log_path = Path(args.log) if args.log else mcenv.log_path()
    usage_file = Path(args.usage) if args.usage else usage_path()
    log = log_totals(log_path)
    usage = usage_records(usage_file)

    if args.reprice:
        if not usage:
            print(f"no usage records in {usage_file}", file=sys.stderr)
            return 1
        reprice(usage, price_from_config(Path(args.reprice)))
        return 0

    if not usage:
        print(f"no usage records in {usage_file}", file=sys.stderr)
        return 1
    rows = compare(log, usage, args.last)
    print("| task_id | calls (log/file) | prompt+completion (log/file) | result |")
    print("|---|---|---|---|")
    failures = 0
    for row in rows:
        if "log" not in row:
            print(f"| {row['task_id']} | \u2014 | \u2014 | {row['reason']} |")
            failures += 1
            continue
        logged, llm = row["log"], row["record"]["llm"]
        log_tokens = logged["prompt"] + logged["completion"]
        file_tokens = llm.get("prompt", 0) + llm.get("completion", 0)
        verdict = "OK" if row["ok"] else "MISMATCH"
        failures += 0 if row["ok"] else 1
        print(f"| {row['task_id']} | {logged['calls']} / {llm.get('calls', 0)} | "
              f"{log_tokens} / {file_tokens} | {verdict} |")
    print(f"\n{len(rows)} tasks, {failures} mismatch(es)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
