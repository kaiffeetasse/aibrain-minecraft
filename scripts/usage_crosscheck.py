#!/usr/bin/env python3
"""WEB-6 6b: the same cost sums the web console shows, plus an optional
check against the provider's own usage page.

Why a second implementation: the tiles on `/runs` are TypeScript
(`web/src/lib/costs.ts`). A number nobody can reproduce is a number nobody
should trust, so this script computes the identical buckets from the same
`aibrain.usage/1` telemetry lines. `--json` prints exactly the fields the API
returns (`today`, `window`, `byModel`, `byRole`, `price`); a lab run compares
both outputs key by key.

The provider comparison is deliberately manual: DeepSeek's dashboard is the
only place with billed tokens, so the human pastes its numbers in and the
script prints the deviation. It never invents a provider figure.

Usage:
    python3 scripts/usage_crosscheck.py                      # 7 days, table
    python3 scripts/usage_crosscheck.py --days 1 --json
    python3 scripts/usage_crosscheck.py --provider-prompt 218000 --provider-completion 3900
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILES = [ROOT / "testserver-survival" / "config" / "aibrain" / "telemetry" / "usage.jsonl"]
SCHEMA = "aibrain.usage/1"


def load_lines(paths: list[Path]) -> list[dict]:
    records: list[dict] = []
    for path in paths:
        if not path.is_file():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and record.get("schema") == SCHEMA:
                records.append(record)
    return records


def parse_started(value: object) -> datetime | None:
    """Telemetry writes naive local timestamps; the web parses them the same way."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def clean_task(value: object) -> str:
    if not isinstance(value, str):
        return "Aufgabe"
    return value.strip().strip('"') or "Aufgabe"


def to_cost(record: dict) -> dict:
    llm = record.get("llm") or {}
    usd = llm.get("usd")
    priced = not (record.get("priced") is False or not isinstance(usd, (int, float)))
    return {
        "taskId": record.get("task_id") or "—",
        "task": clean_task(record.get("task")),
        "started": record.get("started") or "",
        "startedAt": parse_started(record.get("started")),
        "outcome": record.get("outcome") or "—",
        "source": record.get("source") or "task",
        "role": record.get("role"),
        "model": record.get("model"),
        "calls": int(llm.get("calls") or 0),
        "prompt": int(llm.get("prompt") or 0),
        "cacheHit": int(llm.get("cacheHit") or 0),
        "completion": int(llm.get("completion") or 0),
        "usd": float(usd) if priced and usd is not None else None,
        "estimated": llm.get("estimated") is True,
        "durationMs": int(record.get("duration_ms") or 0),
    }


def task_costs(records: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {}
    for record in records:
        cost = to_cost(record)
        key = cost["taskId"] if cost["taskId"] != "—" else f"{cost['task']}:{cost['started']}"
        previous = by_id.get(key)
        if previous is None:
            by_id[key] = cost
            continue
        # same rule as the web: a priced line beats an unpriced one
        if previous["usd"] is None and cost["usd"] is not None:
            by_id[key] = cost
        elif previous["usd"] is not None and cost["usd"] is not None and cost["calls"] > previous["calls"]:
            by_id[key] = cost
    return sorted(by_id.values(), key=lambda cost: cost["startedAt"] or datetime.min, reverse=True)


def bucket(costs: list[dict]) -> dict:
    result = {
        "tasks": 0,
        "ok": 0,
        "calls": 0,
        "prompt": 0,
        "cacheHit": 0,
        "completion": 0,
        "usd": 0.0,
        "unpriced": 0,
        "estimated": 0,
        "playSeconds": 0.0,
        "usdPerPlayHour": None,
    }
    for cost in costs:
        result["tasks"] += 1
        if str(cost["outcome"]).lower().startswith("ok"):
            result["ok"] += 1
        result["calls"] += cost["calls"]
        result["prompt"] += cost["prompt"]
        result["cacheHit"] += cost["cacheHit"]
        result["completion"] += cost["completion"]
        result["playSeconds"] += cost["durationMs"] / 1000
        if cost["estimated"]:
            result["estimated"] += 1
        if cost["usd"] is None:
            result["unpriced"] += 1
        else:
            result["usd"] += cost["usd"]
    if result["playSeconds"] > 0:
        result["usdPerPlayHour"] = result["usd"] / result["playSeconds"] * 3600
    return result


def start_of_day(at: datetime) -> datetime:
    return at.replace(hour=0, minute=0, second=0, microsecond=0)


def report(records: list[dict], now: datetime, days: int) -> dict:
    span = max(1, min(30, days))
    costs = task_costs(records)
    day_start = start_of_day(now)
    window_start = day_start - timedelta(days=span - 1)
    inside = [c for c in costs if c["startedAt"] is not None and window_start <= c["startedAt"] <= now]
    today = [c for c in inside if c["startedAt"] >= day_start]

    by_model: dict[str, dict] = defaultdict(lambda: {"tasks": 0, "usd": 0.0, "unpriced": 0})
    by_role: dict[str, dict] = defaultdict(lambda: {"tasks": 0, "usd": 0.0})
    by_source: dict[str, dict] = defaultdict(lambda: {"tasks": 0, "usd": 0.0})
    for cost in inside:
        model = by_model[cost["model"] or "unbekannt"]
        model["tasks"] += 1
        if cost["usd"] is None:
            model["unpriced"] += 1
        else:
            model["usd"] += cost["usd"]
        role = by_role[cost["role"] or "allrounder"]
        role["tasks"] += 1
        if cost["usd"] is not None:
            role["usd"] += cost["usd"]
        source = by_source[cost["source"]]
        source["tasks"] += 1
        if cost["usd"] is not None:
            source["usd"] += cost["usd"]

    currency = next((r.get("price", {}).get("currency") for r in records if r.get("price")), None)
    window = bucket(inside)
    return {
        "days": span,
        "now": now.isoformat(),
        "today": bucket(today),
        "window": window,
        "byModel": dict(by_model),
        "byRole": dict(by_role),
        "bySource": dict(by_source),
        "tasks": [
            {key: value for key, value in cost.items() if key != "startedAt"} for cost in inside
        ],
        "price": {
            "configured": any(cost["usd"] is not None for cost in inside),
            "currency": currency or "USD",
            "unpriced": window["unpriced"],
        },
    }


def deviation(ours: int | float, provider: int | float | None) -> str:
    if provider is None:
        return "—"
    if provider == 0:
        return "n/a" if ours == 0 else "∞"
    return f"{(ours - provider) / provider * 100:+.1f} %"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--file", type=Path, action="append", dest="files", help="telemetry file (repeatable)")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--provider-prompt", type=int, default=None, help="prompt tokens on the provider page")
    parser.add_argument("--provider-completion", type=int, default=None, help="completion tokens on the provider page")
    parser.add_argument("--now", help="ISO timestamp for a reproducible window (default: local now)")
    args = parser.parse_args(argv)

    files = args.files or DEFAULT_FILES
    now = datetime.fromisoformat(args.now) if args.now else datetime.now()
    result = report(load_lines(files), now, args.days)
    result["files"] = [str(path) for path in files if Path(path).is_file()]

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        return 0

    window = result["window"]
    today = result["today"]
    print(f"files     {', '.join(result['files']) or 'keine gefunden'}")
    print(f"window    {result['days']} Tage bis {now.isoformat(timespec='seconds')}")
    print(
        f"heute     {today['tasks']:3d} Aufgaben  ${today['usd']:.4f}"
        f"  {today['calls']:4d} Calls  {today['playSeconds']:.0f}s"
    )
    print(
        f"{result['days']} Tage   {window['tasks']:3d} Aufgaben  ${window['usd']:.4f}"
        f"  {window['calls']:4d} Calls  {window['prompt']:d} ein / {window['cacheHit']:d} cache"
        f" / {window['completion']:d} aus"
    )
    average = window["usd"] / window["tasks"] if window["tasks"] else None
    print(f"pro Aufgabe  {'—' if average is None else f'${average:.4f}'}   pro Spielstunde"
          f"  {'—' if window['usdPerPlayHour'] is None else f'${window['usdPerPlayHour']:.4f}'}")
    if window["unpriced"]:
        print(f"WARN {window['unpriced']} Aufgabe(n) ohne Preis (llm.price fehlt) — nicht als 0 gerechnet")
    if window["estimated"]:
        print(f"WARN {window['estimated']} Aufgabe(n) mit geschätzten Kosten (≈)")
    for model, values in sorted(result["byModel"].items()):
        print(f"  {model:20s} {values['tasks']:3d} Aufgaben  ${values['usd']:.4f}"
              f"  {values['unpriced']} ohne Preis")

    if args.provider_prompt is not None or args.provider_completion is not None:
        print("Gegenprobe gegen die Anbieter-Zahlen (nur Fenster, nur bezahlte/alle Tokens):")
        print(f"  prompt     {window['prompt']:>10d} vs {args.provider_prompt if args.provider_prompt is not None else '—':>10}"
              f"  {deviation(window['prompt'], args.provider_prompt)}")
        print(f"  completion {window['completion']:>10d} vs {args.provider_completion if args.provider_completion is not None else '—':>10}"
              f"  {deviation(window['completion'], args.provider_completion)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
