#!/usr/bin/env python3
"""Rank the sentences the rules did not understand and show token/cost per route.

Reads ~/.cache/blockmate/unknown.jsonl and metrics.jsonl (or BLOCKMATE_CACHE).
Frequent sentences are candidates for a new rule, a cached plan or a deterministic tool plus tests.

  python3 scripts/distill.py
  python3 scripts/distill.py --top 50 --min-count 2 --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "brain"))
from plans import normalisieren  # noqa: E402


def cache_ordner() -> Path:
    return Path(os.environ.get("BLOCKMATE_CACHE") or Path.home() / ".cache/blockmate")


def lese_jsonl(pfad: Path | str) -> list[dict]:
    try:
        zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    eintraege = []
    for zeile in zeilen:
        try:
            wert = json.loads(zeile)
        except ValueError:
            continue
        if isinstance(wert, dict):
            eintraege.append(wert)
    return eintraege


def rangliste(eintraege: list[dict], top: int | None = 20, min_count: int = 1) -> list[dict]:
    gruppen: dict[str, dict] = {}
    for eintrag in eintraege:
        if not isinstance(eintrag, dict):
            continue
        text = eintrag.get("text")
        if not isinstance(text, str):
            continue
        schluessel = normalisieren(text)
        if not schluessel:
            continue
        gruppe = gruppen.setdefault(schluessel, {"text": schluessel[:300], "count": 0,
                                                 "routes": Counter(), "last_seen": 0})
        gruppe["count"] += 1
        gruppe["routes"][str(eintrag.get("route") or "unknown")] += 1
        zeit = eintrag.get("zeit")
        if isinstance(zeit, (int, float)) and zeit > gruppe["last_seen"]:
            gruppe["last_seen"] = zeit
    rows = [{"text": gruppe["text"], "count": gruppe["count"], "routes": dict(gruppe["routes"]),
             "last_seen": gruppe["last_seen"]} for gruppe in gruppen.values() if gruppe["count"] >= min_count]
    rows.sort(key=lambda row: (-row["count"], -row["last_seen"], row["text"]))
    return rows[:top] if top is not None else rows


def route_uebersicht(eintraege: list[dict]) -> dict[str, dict]:
    routes: dict[str, dict] = {}
    for eintrag in eintraege:
        if not isinstance(eintrag, dict):
            continue
        name = str(eintrag.get("route") or "unknown")
        route = routes.setdefault(name, {"count": 0, "tokens": 0, "usd": 0.0, "ms": 0.0, "cache_hits": 0})
        route["count"] += 1
        route["tokens"] += int(eintrag.get("tokens") or 0)
        route["usd"] += float(eintrag.get("usd") or 0.0)
        route["ms"] += float(eintrag.get("ms") or 0.0)
        if eintrag.get("cache_hit"):
            route["cache_hits"] += 1
    for route in routes.values():
        route["avg_ms"] = round(route.pop("ms") / route["count"], 1) if route["count"] else 0.0
        route["usd"] = round(route["usd"], 6)
    return routes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--unknown", type=Path, default=cache_ordner() / "unknown.jsonl")
    parser.add_argument("--metrics", type=Path, default=cache_ordner() / "metrics.jsonl")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--min-count", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rang = rangliste(lese_jsonl(args.unknown), args.top, args.min_count)
    routes = route_uebersicht(lese_jsonl(args.metrics))
    if args.json:
        print(json.dumps({"unknown": rang, "routes": routes}, ensure_ascii=False, indent=1))
        return 0
    if not rang:
        print("No unanswered sentences yet.")
    else:
        print(f"Unanswered by rules (top {len(rang)}):")
        for row in rang:
            routes_text = ", ".join(f"{name}={zahl}" for name, zahl in sorted(row["routes"].items()))
            print(f"  {row['count']:>4}  {row['text']}  [{routes_text}]")
    if routes:
        print("Routes:")
        for name, route in sorted(routes.items()):
            print(f"  {name:<8} count={route['count']} tokens={route['tokens']} usd={route['usd']:.6f} "
                  f"avg_ms={route['avg_ms']} cache_hits={route['cache_hits']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
