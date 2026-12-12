#!/usr/bin/env python3
"""Repariert Höhensprünge einer Wegpunktkette mit einem lokalen Umweg (F-067).

Warum: `route_ground.py` misst je Zelle den Geh-Level, aber die Kette aus
`route_plan.py` kennt nur Wasser/Nicht-Wasser — an 13 Stellen steigt der
West-Anmarsch 2–3 Blöcke in einem Schritt. Ein Block-Setzen wäre die zweite
Wahl (Material, Bauordnung); zuerst wird geprüft, ob ein Nachbarzelle-Umweg mit
Zwischenhöhe existiert.

Modell: die Zelle gilt als begehbar, wenn `route_ground.surface()` einen Boden
findet (kein ``loch``) und der Höhensprung zur Nachbarzelle höchstens +1 ist
(Vanilla-Schritt; Abstieg bis 4 wie im Pfadplaner MAX_DROP). Wasserzellen
zählen mit ihrer Oberkante (Brückenzelle), damit der reparierte Weg dieselben
5 Brückenzellen benutzt wie der Plan.

Der Umweg wird als Dijkstra über ein lokales Fenster (Standard ±4 Zellen um die
Kante) gesucht: Kosten = Weglänge, ein Umweg ist also nur so lang wie nötig.

Exit 0 = jede Kante hat höchstens 1 Block Sprung; Exit 1 = mindestens eine
Kante bleibt unreparierbar (dann hilft nur eine gesetzte Trittstufe); Exit 2 =
Chunk nicht geladen (kein Beweis möglich).

Usage:
  python3 scripts/route_repair.py --waypoints state/route-west-step1-waypoints-2026-12-12.txt \
      --out state/route-west-step1-fixed.txt --forceload
"""
from __future__ import annotations

import argparse
import heapq
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402
from route_ground import surface  # noqa: E402
from route_mask import env, parse_waypoints, unloaded_chunks, walk_points  # noqa: E402

MAX_UP = 1        # Vanilla-Schrittweite
MAX_DOWN = -4     # Pfadplaner MAX_DROP (F-038)


def neighbours(p: tuple[int, int]):
    x, z = p
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx or dz:
                yield (x + dx, z + dz)


def plan_detour(levels: dict, a: tuple[int, int], b: tuple[int, int], radius: int = 4,
                wet: frozenset = frozenset()) -> list[tuple[int, int]] | None:
    """Kürzester Weg a→b, dessen Kanten höchstens eine Stufe hoch sind.

    ``levels`` bildet (x,z) → Geh-Level (``None`` = kein Boden). Zellen ohne
    Eintrag gelten als unbekannt und werden nicht benutzt — geraten wird nicht.
    """
    if levels.get(a) is None or levels.get(b) is None:
        return None
    span = radius + max(abs(b[0] - a[0]), abs(b[1] - a[1]))
    lo_x, hi_x = min(a[0], b[0]) - span, max(a[0], b[0]) + span
    lo_z, hi_z = min(a[1], b[1]) - span, max(a[1], b[1]) + span

    dist: dict[tuple[int, int], float] = {a: 0.0}
    prev: dict[tuple[int, int], tuple[int, int]] = {}
    queue: list[tuple[float, tuple[int, int]]] = [(0.0, a)]
    seen: set[tuple[int, int]] = set()
    while queue:
        d, cell = heapq.heappop(queue)
        if cell in seen:
            continue
        seen.add(cell)
        if cell == b:
            path: list[tuple[int, int]] = [cell]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return list(reversed(path))
        here = levels.get(cell)
        if here is None:
            continue
        for nxt in neighbours(cell):
            if not (lo_x <= nxt[0] <= hi_x and lo_z <= nxt[1] <= hi_z):
                continue
            there = levels.get(nxt)
            if there is None:                      # unbekannt oder Loch
                continue
            if there - here > MAX_UP or there - here < MAX_DOWN:
                continue
            step = 1.4142 if (nxt[0] != cell[0] and nxt[1] != cell[1]) else 1.0
            # Wasser ist kein Verbot (5 Brückenzellen liegen planmäßig im Band),
            # aber jede nasse Zelle kostet einen Brückenblock — Umwege laufen
            # deshalb nur über Wasser, wenn es keinen trockenen Weg gibt.
            if nxt in wet:
                step *= 40
            nd = d + step
            if nd < dist.get(nxt, float("inf")):
                dist[nxt] = nd
                prev[nxt] = cell
                heapq.heappush(queue, (nd, nxt))
    return None


def jumps(chain: list[tuple[int, int]], levels: dict) -> list[int]:
    """Indizes der Kanten mit Sprung > MAX_UP (Löcher zählen nicht als Sprung)."""
    out = []
    for i, (a, b) in enumerate(zip(chain, chain[1:])):
        la, lb = levels.get(a), levels.get(b)
        if la is None or lb is None:
            continue
        if lb - la > MAX_UP:
            out.append(i)
    return out


def measure(session: Session, cells, foot: int, levels: dict | None = None,
            wet: set | None = None) -> dict:
    """Messt die Geh-Level der Zellen, einmal je Zelle (Cache über den Lauf)."""
    levels = {} if levels is None else levels
    for x, z in cells:
        if (x, z) in levels:
            continue
        kind, level = surface(session, x, z, foot)
        levels[(x, z)] = None if kind == "loch" else level
        if kind == "wasser" and wet is not None:
            wet.add((x, z))
    return levels


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--waypoints", required=True)
    ap.add_argument("--out")
    ap.add_argument("--foot", type=int, default=62)
    ap.add_argument("--radius", type=int, default=4,
                    help="Fenstergröße um eine Kante für den Umweg")
    ap.add_argument("--rounds", type=int, default=60)
    ap.add_argument("--forceload", action="store_true")
    ap.add_argument("--json")
    args = ap.parse_args()

    with open(args.waypoints, encoding="utf-8") as fh:
        chain = walk_points(parse_waypoints(fh.read()), 1.0)

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                      e["AIBRAIN_MC_RCON_PASSWORD"])
    window = None
    levels: dict = {}
    wet: set = set()
    report: dict = {"input_points": len(chain)}
    try:
        if args.forceload:
            pad = 8
            window = (min(p[0] for p in chain) - pad, min(p[1] for p in chain) - pad,
                      max(p[0] for p in chain) + pad, max(p[1] for p in chain) + pad)
            print(session.cmd(f"forceload add {window[0]} {window[1]} "
                              f"{window[2]} {window[3]}").strip())
        gone = unloaded_chunks(session, [p[0] for p in chain], [p[1] for p in chain])
        if gone:
            print(f"FEHLER: {len(gone)} Chunk(s) nicht geladen — kein Beweis (--forceload).")
            return 2

        measured_cells = 0
        # 1. die ganze Kette einmal messen (sonst ist "kein Sprung" nur "nicht gemessen")
        levels = measure(session, chain, args.foot, levels, wet)
        measured_cells += len(levels)
        blocked: set[tuple[tuple[int, int], tuple[int, int]]] = set()
        for _ in range(args.rounds):
            bad = [i for i in jumps(chain, levels) if (chain[i], chain[i + 1]) not in blocked]
            if not bad:
                break
            i = bad[0]
            a, b = chain[i], chain[i + 1]
            # Fenster um die Kante messen
            cells = {(x, z)
                     for x in range(min(a[0], b[0]) - args.radius, max(a[0], b[0]) + args.radius + 1)
                     for z in range(min(a[1], b[1]) - args.radius, max(a[1], b[1]) + args.radius + 1)}
            before = len(levels)
            levels = measure(session, cells, args.foot, levels, wet)
            measured_cells += len(levels) - before
            path = None
            lo, hi = i, i + 1
            # Ein +2-Ziel ist oft eine 1-Block-Säule: der Umweg führt dann *um*
            # die Zelle herum, also muss sie aus der Kette fallen (nicht nur
            # Nachbarn eingefügt werden) — sonst bleibt die letzte Kante +2.
            for off_a, off_b in ((0, 0), (-1, 0), (0, 1), (-1, 1), (0, 2), (-2, 1), (-1, 2), (-2, 2)):
                j, k = i + off_a, i + 1 + off_b
                if j < 0 or k > len(chain) - 1 or k <= j:
                    continue
                before = len(levels)
                cells = {(x, z)
                         for x in range(min(chain[j][0], chain[k][0]) - args.radius,
                                        max(chain[j][0], chain[k][0]) + args.radius + 1)
                         for z in range(min(chain[j][1], chain[k][1]) - args.radius,
                                        max(chain[j][1], chain[k][1]) + args.radius + 1)}
                levels = measure(session, cells, args.foot, levels, wet)
                measured_cells += len(levels) - before
                path = plan_detour(levels, chain[j], chain[k], args.radius, frozenset(wet))
                if path and len(path) >= 2:
                    lo, hi = j, k
                    break
            if not path or len(path) < 2:
                print(f"KEIN UM WEG für {a} -> {b} (Sprung "
                      f"{levels[b] - levels[a]:+d}) — Trittstufe nötig.")
                report.setdefault("stuck", []).append({"from": a, "to": b,
                                                       "delta": levels[b] - levels[a]})
                blocked.add((a, b))
                continue
            start_cell, end_cell = chain[lo], chain[hi]
            chain = chain[:lo + 1] + path[1:-1] + chain[hi:]
            report.setdefault("repairs", []).append(
                {"edge": [list(a), list(b)], "detour": [list(start_cell), list(end_cell)],
                 "via": [list(p) for p in path[1:-1]]})
            print(f"Umweg {start_cell} -> {end_cell} (Kante {a}->{b}): "
                  + " → ".join(str(p) for p in path))
        report["measured_cells"] = measured_cells

        # Endkontrolle über die ganze Kette (misst nur, was noch fehlt)
        holes, left = [], []
        before = len(levels)
        levels = measure(session, chain, args.foot, levels, wet)
        measured_cells += len(levels) - before
        for a, b in zip(chain, chain[1:]):
            la, lb = levels[a], levels[b]
            if la is None or lb is None:
                holes.append({"from": a, "to": b})
            elif lb - la > MAX_UP or lb - la < MAX_DOWN:
                left.append({"from": a, "to": b, "delta": lb - la})
        report["wet_cells"] = sorted(wet)
        report["holes"] = holes
        report["left"] = left
        report["points"] = len(chain)
        print(f"{len(chain)} Punkte, {len(report.get('repairs', []))} Umwege, "
              f"{len(left)} offene Kanten, {len(holes)} Löcher, "
              f"{measured_cells} Zellen gemessen")
        for item in left[:20]:
            print(f"  offen: {item['from']} -> {item['to']}: {item['delta']}")
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(";".join(f"{x},{z}" for x, z in chain) + "\n")
            print(f"Kette: {args.out}")
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(report, fh, indent=1)
            print(f"Rohdaten: {args.json}")
    finally:
        if window:
            session.cmd(f"forceload remove {window[0]} {window[1]} {window[2]} {window[3]}")
            print("forceload nachher: " + session.cmd("forceload query").strip())
        session.close()

    return 0 if not report.get("left") and not report.get("holes") else 1


if __name__ == "__main__":
    raise SystemExit(main())
