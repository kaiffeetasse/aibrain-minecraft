#!/usr/bin/env python3
"""Cross-job lock for the AIBrain cron tracks.

Two cron jobs (core and product) may fire at overlapping times. This lock makes
sure only one agent works in the repo at a time; the other exits silently.

Usage:
    python3 scripts/cron_lock.py acquire [--ttl 5400]   # exit 0 = acquired, 3 = busy
    python3 scripts/cron_lock.py release
    python3 scripts/cron_lock.py status                 # prints JSON, exit 0/3

The lock is a JSON file with pid/host/started. A lock whose pid is gone or
older than the TTL is stale and gets taken over. The file is never required
for correctness of the repo, only for serialising agent runs.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
from pathlib import Path

LOCK = Path(os.environ.get("AIBRAIN_LOCK_PATH",
                            Path(__file__).resolve().parent.parent / "state" / "cron.lock"))
DEFAULT_TTL = 2700  # 45 minutes: one agent run, released explicitly at the end


def read() -> dict | None:
    try:
        return json.loads(LOCK.read_text())
    except (OSError, ValueError):
        return None


def stale(entry: dict, ttl: int) -> bool:
    """Age-only: the acquiring CLI exits immediately, so its pid is always gone."""
    started = float(entry.get("started", 0))
    return (time.time() - started) > ttl


def status(args: argparse.Namespace) -> int:
    entry = read()
    if not entry:
        print(json.dumps({"locked": False}))
        return 0
    info = {
        "locked": True,
        "stale": stale(entry, args.ttl),
        "pid": entry.get("pid"),
        "host": entry.get("host"),
        "age_s": round(time.time() - float(entry.get("started", 0))),
        "track": entry.get("track"),
    }
    print(json.dumps(info))
    return 3 if info["locked"] and not info["stale"] else 0


def acquire(args: argparse.Namespace) -> int:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    entry = read()
    if entry and not stale(entry, args.ttl):
        print(json.dumps({"acquired": False, "held_by": entry}))
        return 3
    payload = {
        "pid": os.getpid(),
        "host": socket.gethostname(),
        "started": time.time(),
        "track": args.track,
    }
    tmp = LOCK.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload))
    os.replace(tmp, LOCK)
    print(json.dumps({"acquired": True, "track": args.track, "pid": os.getpid()}))
    return 0


def release(args: argparse.Namespace) -> int:
    """Anyone may release: the CLI that acquired the lock is already gone."""
    entry = read()
    LOCK.unlink(missing_ok=True)
    print(json.dumps({"released": True, "previous": entry}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["acquire", "release", "status"])
    parser.add_argument("--ttl", type=int, default=DEFAULT_TTL)
    parser.add_argument("--track", default="core")
    args = parser.parse_args()
    return {"acquire": acquire, "release": release, "status": status}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
