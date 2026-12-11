#!/usr/bin/env python3
"""Auswertung des Bewegungsprotokolls: wo wurde gesprungen, und warum?

Liest `state/motion-YYYY-MM-DD.jsonl` (schreibt `scripts/motion_log.py`) und
`state/rcon.jsonl` (jeder RCON-Befehl) und stellt beides neben die Neustarts aus
dem Journal — damit ist ein „Teleport" einer Ursache zuzuordnen statt geraten.

Beispiele:
  python3 scripts/motion_report.py                 # heute
  python3 scripts/motion_report.py --day 2026-12-10
  python3 scripts/motion_report.py --jumps-only
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "..", "state")


def read_jsonl(path: str):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def restarts(day: str) -> list[str]:
    try:
        output = subprocess.run(
            ["journalctl", "-u", "aibrain-client", "--since", f"{day} 00:00", "--until", f"{day} 23:59",
             "--no-pager", "--output", "short-iso"],
            capture_output=True, text=True, timeout=20,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.split(" ", 2)[0][11:19] for line in output.splitlines() if "Started aibrain-client" in line]


def is_join_jump(entry: dict) -> bool:
    """Ein „Sprung" aus (0,0,0) ist kein Teleport, sondern der Welt-Ladevorgang (F-031).

    Der Client meldet beim Join kurz `pos=[0,0,0]` mit `detail="idle"`; der
    Abstand zur ersten echten Position ist dann die Distanz zum Spawn.
    """
    frm = entry.get("from") or []
    return len(frm) == 3 and all(abs(float(v)) < 0.01 for v in frm)


def split_jumps(entries) -> tuple[list[dict], list[dict]]:
    """Teilt die Bewegungszeilen in (echte Sprünge, Join-Artefakte)."""
    jumps, joins = [], []
    for entry in entries:
        if entry.get("type") not in ("jump", "external_move"):
            continue
        (joins if is_join_jump(entry) else jumps).append(entry)
    return jumps, joins


def main() -> int:
    parser = argparse.ArgumentParser(description="Bewegungsprotokoll auswerten")
    parser.add_argument("--day", default=datetime.now().strftime("%Y-%m-%d"))
    parser.add_argument("--jumps-only", action="store_true")
    args = parser.parse_args()

    motion = os.path.join(STATE, f"motion-{args.day}.jsonl")
    rows = list(read_jsonl(motion))
    events = collections.Counter()
    per_hour: collections.Counter = collections.Counter()
    for entry in rows:
        events[entry.get("type", "?")] += 1
    jumps, joins = split_jumps(rows)
    for entry in jumps:
        per_hour[entry["ts"][11:13]] += 1

    starts = restarts(args.day)
    rcon_tp = [e for e in read_jsonl(os.path.join(STATE, "rcon.jsonl"))
               if e.get("ts", "").startswith(args.day) and " tp " in f" {e.get('command', '')} "]

    print(f"Bewegungsprotokoll {args.day}")
    print(f"  Datei: {motion} {'(fehlt)' if not os.path.exists(motion) else ''}")
    print("  Ereignisse: " + (", ".join(f"{k} {v}" for k, v in sorted(events.items())) or "keine"))
    print(f"  Client-Neustarts: {len(starts)}" + (f" — {', '.join(starts)}" if starts else ""))
    print(f"  RCON-teleports: {len(rcon_tp)}" + (f" — {[e['command'][:40] for e in rcon_tp]}" if rcon_tp else ""))
    if per_hour:
        print("  Sprünge je Stunde: " + ", ".join(f"{h}:00 {c}×" for h, c in sorted(per_hour.items())))

    if jumps:
        print("\nSprünge:")
        for entry in jumps[-20:]:
            ts = entry["ts"][11:19]
            if entry["type"] == "jump":
                print(f"  {ts}  {entry['delta']:.1f} Blöcke  {entry['from']} → {entry['to']}  ({entry.get('detail', '')})")
            else:
                print(f"  {ts}  {entry.get('delta', 0):.1f} Blöcke  {entry.get('from')} → {entry.get('to')}  (Server-Korrektur)")
    elif not args.jumps_only:
        print("\nKeine Sprünge im Protokoll.")
    if joins:
        print("\nJoins (Position 0,0,0 vor dem Laden, kein Sprung):")
        for entry in joins[-10:]:
            print(f"  {entry['ts'][11:19]}  {entry.get('delta', 0):.1f} Blöcke bis zur echten Position "
                  f"{entry.get('to')}  ({entry.get('detail', '')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
