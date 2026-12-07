#!/usr/bin/env python3
"""BOT-1 evidence: re-read the last three `shelter-night` records and recompute AC1–AC3.

Run from the repo root:  python3 scratch/verify_bot1.py
No server contact, no agent answer: only `state/runs.jsonl`.
"""
import json
import math
from pathlib import Path

RUNS = Path(__file__).resolve().parent.parent / "state" / "runs.jsonl"


def main() -> int:
    runs = [json.loads(line) for line in RUNS.read_text(encoding="utf-8").splitlines() if line.strip()]
    shelter = [r for r in runs if r.get("id") == "shelter-night" and not r.get("infra")][-3:]
    if len(shelter) < 3:
        print("FAIL: fewer than three shelter-night records")
        return 1
    ok = True
    for record in shelter:
        pos = record["position"]
        start = record["start"]
        centre = (math.floor(start[0]) + 0.5, math.floor(start[2]) + 0.5)
        distance = math.hypot(pos[0] - centre[0], pos[2] - centre[1])
        same_cell = math.floor(pos[0]) == math.floor(start[0]) and math.floor(pos[2]) == math.floor(start[2])
        checks = {c["name"]: c["ok"] for c in record["checks"]}
        reset = record.get("start_inventory_reset")
        line_ok = bool(record["passed"]) and same_cell and distance < 0.3 and checks.get("alive") \
            and checks.get("shelter") and reset == {"minecraft:dirt": 64}
        ok = ok and line_ok
        print(f"{record['ts']} {'OK ' if line_ok else 'BAD'} "
              f"passed={record['passed']} checks={checks} start={start} pos={pos} "
              f"same_cell={same_cell} distance={distance:.3f} reset={reset} "
              f"run_id={record.get('run_id')}")
    # AC4: one BuildBoxTask ok line per run, no gap(s) left, counted in the run log next to the data.
    log = Path(__file__).resolve().parent.parent / "testserver-survival" / "logs" / "latest.log"
    if log.is_file():
        text = log.read_text(encoding="utf-8", errors="replace")
        print(f"log: BuildBoxTask ok = {text.count('BuildBoxTask ok:')}, "
              f"gap(s) left = {text.count('gap(s) left')}")
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
