#!/usr/bin/env python3
"""Boden- und Stufenprüfung für eine Wegpunktkette — ohne Client (F-066).

Warum: `route_mask.py` prüft nur `minecraft:water`. Luft, Ranken und unbekannte
Blöcke lesen dort identisch „trocken" — ein Loch im Weg wäre unsichtbar geblieben.
Dieses Skript beantwortet die eigentliche Frage: steht unter jedem Wegpunkt
Boden, und ist der Höhenunterschied zwischen zwei Punkten höchstens eine Stufe?

Modell: ab ``--foot`` (Standard 62, Gehebene der Route) wird jede Zelle von
oben (foot+1) nach unten (foot-2) gelesen. „Nicht Boden" ist alles, was per
Block-Tag ``#minecraft:replaceable`` ersetzbar ist — Luft, Ranke, Farn, Gras —
denn genau diese Blöcke blockieren den Spieler nicht. Der erste Block, der
weder ersetzbar noch Wasser ist, ist der Boden; seine Oberkante ist der
Geh-Level. Wasser zählt als Oberfläche (Brückenzelle, ``wasser``).

Ein einzelner unbekannter Block über dem Boden ist damit kein falscher Mangel
mehr: `minecraft:air` als Prädikat hätte Ranken/Farn als „Wand" gelesen
(erster Anlauf 12.12.: 52 Phantom-Stufensprünge, LEARNINGS).

Exit 0 = überall Boden, keine Kante springt mehr als 1 Block, kein Loch.
Exit 1 = Mängelliste (``loch``/``stufe2`` oder Sprung > 1) mit Koordinaten und
dem RCON-Beweisbefehl. Exit 2 = Chunk nicht geladen (kein Beweis möglich).

Usage:
  python3 scripts/route_ground.py --waypoints state/route-west-step1.txt --forceload
  python3 scripts/route_ground.py --route "672,-478;660,-460;600,-400" --step 1
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session, probe  # noqa: E402
from route_mask import env, parse_waypoints, unloaded_chunks, walk_points  # noqa: E402

PASSABLE = "#minecraft:replaceable"
# Baumkronen sind **kein** Boden: mit einem großen Messfenster (``--up``) liest
# `surface()` sonst das Blätterdach als Geh-Level (F-074). ``--canopy`` lässt
# Laub und Stämme als Hindernis *über* dem Boden durchfallen.
CANOPY = ("#minecraft:leaves", "#minecraft:logs")


def surface_detail(session: Session, x: int, z: int, foot: int, up: int = 2,
                   canopy: bool = False) -> tuple[str, int | None, int]:
    """Wie :func:`surface`, liefert zusätzlich die Zahl der Kronenblöcke.

    Mit ``canopy=True`` zählen ``#minecraft:leaves``/``#minecraft:logs`` als
    durchlässig (der Bot kann sie abbauen, sie tragen ihn nicht). Das ist die
    einzige ehrliche Art, unter einem Dschungeldach den echten Boden zu lesen.
    """
    skipped = 0
    for y in range(foot + up, foot - 3, -1):
        wet, err = probe(session, x, y, z, "minecraft:water")
        if err:
            raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err}")
        if wet:
            return "wasser", foot + 1, skipped
        free, err = probe(session, x, y, z, PASSABLE)
        if err:
            raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err}")
        if not free and canopy:
            for tag in CANOPY:
                hit, err = probe(session, x, y, z, tag)
                if err:
                    raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err}")
                if hit:
                    free = True
                    skipped += 1
                    break
        if not free:                      # fester Block = Boden dieser Säule
            # ``foot`` ist die Boden-Ebene (Block-y), nicht der Fußpunkt des Spielers:
            # ein Block auf y62 trägt den Bot auf y63. Ein Wasserblock auf y62 wird
            # von einer Brückenzelle ersetzt — dieselbe Oberkante.
            level = y + 1
            delta = level - (foot + 1)
            kind = {0: "ok", 1: "treppe"}.get(delta, "stufe2" if delta > 1 else "tief")
            return kind, level, skipped
    return "loch", None, skipped          # zwei Blöcke tief nichts Festes


def surface(session: Session, x: int, z: int, foot: int, up: int = 2) -> tuple[str, int | None]:
    """Oberkante des Bodens in der Zelle (x,z) im Fenster foot-up … foot+2.

    ``up`` ist die Fensterhöhe **über** der Gehebene. F-075: mit dem alten
    starren Fenster (foot+2) liest die Prüfung am Dorfrand (Oberfläche y72)
    einen Block *im* Hügel als „Boden" und meldet „Exit 0", obwohl dort eine
    4-Block-Stufe steht. Wege mit Relief > 2 Blöcken brauchen ``--up``.
    """
    kind, level, _ = surface_detail(session, x, z, foot, up)
    return kind, level


def check(session: Session, pts: list[tuple[int, int]], foot: int, up: int = 2,
          canopy: bool = False) -> dict:
    dots = walk_points(pts, 1.0)
    gone = unloaded_chunks(session, [p[0] for p in dots], [p[1] for p in dots])
    if gone:
        print(f"FEHLER: {len(gone)} Chunk(s) der Route nicht geladen — "
              "ein fehlender Block wäre kein Beweis (--forceload nutzen).")
        return {"unloaded": len(gone), "dots": len(dots)}

    cells = []
    counts: dict[str, int] = {}
    canopy_cells = 0
    for x, z in dots:
        kind, level, skipped = surface_detail(session, x, z, foot, up, canopy)
        counts[kind] = counts.get(kind, 0) + 1
        if skipped:
            canopy_cells += 1
        cells.append({"x": x, "z": z, "kind": kind, "level": level, "foot": foot,
                      "canopy": skipped})

    # Absolute Höhe ist kein Mangel — nur ein Loch (nichts Festes) und ein
    # relativer Sprung > 1 blockieren den Bot.
    holes = [c for c in cells if c["kind"] == "loch"]
    steps = []
    for a, b in zip(cells, cells[1:]):
        if a["level"] is None or b["level"] is None:
            continue
        delta = b["level"] - a["level"]
        # +1 ist die Vanilla-Schrittweite, -1…-4 fällt der Planer (MAX_DROP 4, F-038).
        if delta > 1 or delta < -4:
            steps.append({"from": [a["x"], a["z"]], "to": [b["x"], b["z"]],
                          "delta": delta})
    print(f"{len(dots)} Punkte, Gehebene y{foot}: " +
          ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) +
          (f", Krone über {canopy_cells} Zelle(n) durchfallen" if canopy else ""))
    if holes:
        print(f"MÄNGEL: {len(holes)} Zelle(n) ohne begehbaren Boden:")
        for c in holes[:20]:
            print(f"  {c['kind']}: {c['x']}/{c['z']}  "
                  f"(Beweis: execute if block {c['x']} {foot - 1} {c['z']} {PASSABLE})")
    if steps:
        print(f"MÄNGEL: {len(steps)} Kante(n) mit mehr als 1 Block Höhensprung:")
        for s in steps[:20]:
            print(f"  {s['from']} -> {s['to']}: {s['delta']:+d} Blöcke")
    return {"dots": len(dots), "foot": foot, "counts": counts, "unloaded": 0,
            "canopy_cells": canopy_cells,
            "holes": holes, "steps": steps, "cells": cells}


def main() -> int:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--route", help='"x,z;x,z;…"')
    src.add_argument("--waypoints", help="Datei mit derselben Semikolon-Kette")
    ap.add_argument("--step", type=float, default=1.0,
                    help="Verdichtung zwischen Wegpunkten (Standard 1 Block)")
    ap.add_argument("--foot", type=int, default=62, help="Gehebene (Standard 62)")
    ap.add_argument("--up", type=int, default=2,
                    help="Fensterhöhe über der Gehebene (Standard 2; für Wege mit Relief > 2 nötig)")
    ap.add_argument("--canopy", action="store_true",
                    help="Laub/Stämme als durchlässig zählen (Boden unter Baumkronen, F-074)")
    ap.add_argument("--forceload", action="store_true",
                    help="Fenster für die Dauer der Messung laden")
    ap.add_argument("--json")
    args = ap.parse_args()

    text = args.route
    if args.waypoints:
        with open(args.waypoints, encoding="utf-8") as fh:
            text = fh.read()
    pts = parse_waypoints(text)
    if args.step != 1.0:
        pts = walk_points(pts, args.step)

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                      e["AIBRAIN_MC_RCON_PASSWORD"])
    window = None
    data: dict = {}
    try:
        if args.forceload:
            pad = 8
            window = (min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad,
                      max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad)
            print(session.cmd(f"forceload add {window[0]} {window[1]} "
                              f"{window[2]} {window[3]}").strip())
        data = check(session, pts, args.foot, args.up, args.canopy)
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=1)
            print(f"Rohdaten: {args.json}")
    finally:
        if window:
            session.cmd(f"forceload remove {window[0]} {window[1]} {window[2]} {window[3]}")
            print("forceload nachher: " + session.cmd("forceload query").strip())
        session.close()

    if data.get("unloaded"):
        return 2
    return 0 if not data.get("holes") and not data.get("steps") else 1


if __name__ == "__main__":
    raise SystemExit(main())
