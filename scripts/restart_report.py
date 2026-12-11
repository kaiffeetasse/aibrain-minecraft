#!/usr/bin/env python3
"""Classify every aibrain-client start of a day (F-017).

The night build kept saying "33 restarts" or "61 restarts" without saying *why*.
This script reads the systemd journal (or a saved journal file) and pairs each
`Started aibrain-client` line with the exit status that follows it, then labels
the start:

  deploy       a safe_restart.sh entry within +-120 s in state/restart.jsonl
  token        exit 3 — launch_fabric.py refused an expired, non-refreshable token
  stopped      exit 0 — clean stop
  terminated   killed by signal (143 = SIGTERM from systemd stop/restart)
  crash        any other non-zero exit
  running      no exit line before the next start / end of log
  unknown      no exit info at all

Numbers come only from the journal; nothing is inferred when the lines are missing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

UNIT = "aibrain-client"
REPO = Path(__file__).resolve().parent.parent

START_RE = re.compile(r"^(?P<ts>\S+)\s+\S+\s+systemd\[\d+\]:\s+Started\s+" + UNIT + r"(?:\.service)?\b")
EXIT_RE = re.compile(r"Main process exited, code=exited, status=(?P<code>\d+)")
SIGNAL_RE = re.compile(r"Main process exited, code=killed, status=(?P<sig>\d+)")
FAILED_RE = re.compile(r"Failed with result '(?P<result>[^']+)'")
CLEAN_RE = re.compile(r"Deactivated successfully\b")


def parse_journal(lines: list[str]) -> list[dict]:
    """Group start lines with the exit line that follows them."""
    starts: list[dict] = []
    current: dict | None = None
    for line in lines:
        m = START_RE.match(line)
        if m:
            current = {"ts": m.group("ts"), "exit": None, "signal": None, "result": None}
            starts.append(current)
            continue
        if current is None:
            continue
        m = EXIT_RE.search(line)
        if m:
            current["exit"] = int(m.group("code"))
            continue
        m = SIGNAL_RE.search(line)
        if m:
            current["signal"] = int(m.group("sig"))
            continue
        m = FAILED_RE.search(line)
        if m:
            current["result"] = m.group("result")
            continue
        if current["exit"] is None and CLEAN_RE.search(line):
            # systemd logs a clean shutdown as "Deactivated successfully" without a
            # "Main process exited" line — count it as exit 0, not as "running".
            current["exit"] = 0
    return starts


def read_deploys(path: Path) -> list[dt.datetime]:
    out: list[dt.datetime] = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("type") != "restart":
            continue
        try:
            out.append(dt.datetime.fromisoformat(rec["ts"]))
        except (KeyError, ValueError):
            continue
    return out


def as_dt(stamp: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(stamp)
    except ValueError:
        return None


def classify(start: dict, deploys: list[dt.datetime]) -> str:
    ts = as_dt(start["ts"])
    if ts is not None:
        tz = ts.tzinfo
        for d in deploys:
            if d.tzinfo is None:
                d = d.replace(tzinfo=tz)
            if abs((ts - d).total_seconds()) <= 120:
                return "deploy"
    if start["signal"] is not None:
        return "terminated" if start["signal"] == 143 else f"signal {start['signal']}"
    if start["exit"] is None:
        return "running" if start["result"] is None else "unknown"
    if start["exit"] == 3:
        return "token"
    if start["exit"] == 0:
        return "stopped"
    return "crash"


def hour_histogram(starts: list[dict]) -> list[tuple[str, int]]:
    buckets: dict[str, int] = {}
    for s in starts:
        ts = as_dt(s["ts"])
        if ts is None:
            continue
        key = ts.strftime("%H:00")
        buckets[key] = buckets.get(key, 0) + 1
    return sorted(buckets.items())


def crash_loops(starts: list[dict], window_s: int = 600, threshold: int = 3) -> list[str]:
    """Returns the start timestamps that begin a crash loop (>=threshold starts in window)."""
    times = [as_dt(s["ts"]) for s in starts]
    times = [t for t in times if t is not None]
    hits = []
    for i, t in enumerate(times):
        inside = [u for u in times[i:] if (u - t).total_seconds() <= window_s]
        if len(inside) >= threshold:
            hits.append(t.isoformat(timespec="seconds"))
            break  # one report per contiguous loop is enough
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--day", default=dt.date.today().isoformat(), help="YYYY-MM-DD (default: today)")
    ap.add_argument("--journal-file", help="read this file instead of calling journalctl")
    ap.add_argument("--restart-log", default=str(REPO / "state" / "restart.jsonl"))
    args = ap.parse_args()

    if args.journal_file:
        lines = Path(args.journal_file).read_text(encoding="utf-8", errors="replace").splitlines()
    else:
        cmd = ["journalctl", "-u", UNIT, "--since", args.day, "--until",
               (dt.date.fromisoformat(args.day) + dt.timedelta(days=1)).isoformat(),
               "--no-pager", "-o", "short-iso"]
        lines = subprocess.run(cmd, check=False, capture_output=True, text=True).stdout.splitlines()

    starts = parse_journal(lines)
    deploys = read_deploys(Path(args.restart_log))
    for s in starts:
        s["kind"] = classify(s, deploys)

    counts: dict[str, int] = {}
    for s in starts:
        counts[s["kind"]] = counts.get(s["kind"], 0) + 1
    without_deploy = len(starts) - counts.get("deploy", 0)

    print(f"Tag {args.day}: {len(starts)} Starts von {UNIT}")
    for kind, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {kind:12s} {n}")
    print("Starts je Stunde: " + (", ".join(f"{h} {n}x" for h, n in hour_histogram(starts)) or "keine"))
    loops = crash_loops(starts)
    print("Crash-Schleifen (>=3 Starts in 10 min): " + (", ".join(loops) if loops else "keine"))
    print(f"Abnahme F-017: {without_deploy} Starts ohne Deploy (Ziel <= 3), "
          f"Crash-Schleifen {len(loops)} (Ziel 0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
