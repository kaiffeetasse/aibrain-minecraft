#!/usr/bin/env python3
"""Blockzensus per RCON in einem Volumen (nur lesen, kein Schreiben).

Warum: der Bett-Plan (F-063/F-064) setzt voraus, dass im Dorf bei `576/0`
ein **Bett** steht — belegt war bisher nur, dass dort `villager` leben.
`locate structure` nennt keine Möbel, `locate biome` sagt nichts über Blöcke.
Also: Grob-Raster über das Dorfvolumen mit dem Block-Tag `#minecraft:beds`,
danach Feinscan (±2) um jeden Treffer, damit die Bettzelle **namentlich**
dasteht.

    python3 scripts/bed_hunt.py --x 556 592 --y 72 82 --z -52 20 --step 3 --forceload
    python3 scripts/bed_hunt.py --block '#minecraft:beds' --json

Regeln (LEARNINGS): ungeladene Chunks sind **kein Nein** — die Antwort
"That position is not loaded" bricht mit Fehler ab, statt als „kein Bett" zu
zählen. `--forceload` lädt das Fenster und gibt es danach wieder frei.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

BEDS = "#minecraft:beds"


def env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


class Probe:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.commands = 0

    def matches(self, x: int, y: int, z: int, block: str) -> bool:
        self.commands += 1
        reply = self.session.cmd(f"execute if block {x} {y} {z} {block}")
        low = reply.lower()
        if "passed" in low:
            return True
        if "failed" in low:
            return False
        if "unknown block tag" in low or "unknown block" in low:
            raise RuntimeError(f"Block/Tag unbekannt: {block!r} -> {reply!r}")
        raise RuntimeError(f"unklare RCON-Antwort auf {x}/{y}/{z} {block}: {reply!r}")


def coarse(probe: Probe, box, step: int, block: str) -> list[tuple[int, int, int]]:
    x0, y0, z0, x1, y1, z1 = box
    hits = []
    for y in range(y0, y1 + 1, step):
        for x in range(x0, x1 + 1, step):
            for z in range(z0, z1 + 1, step):
                if probe.matches(x, y, z, block):
                    hits.append((x, y, z))
    return hits


def fine(probe: Probe, hits, pad: int, block: str) -> list[tuple[int, int, int]]:
    cells: set[tuple[int, int, int]] = set()
    for hx, hy, hz in hits:
        for y in range(hy - pad, hy + pad + 1):
            for x in range(hx - pad, hx + pad + 1):
                for z in range(hz - pad, hz + pad + 1):
                    if (x, y, z) in cells:
                        continue
                    if probe.matches(x, y, z, block):
                        cells.add((x, y, z))
    return sorted(cells)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--x", nargs=2, type=int, required=True)
    parser.add_argument("--y", nargs=2, type=int, required=True)
    parser.add_argument("--z", nargs=2, type=int, required=True)
    parser.add_argument("--step", type=int, default=3, help="Rasterweite des Grobscans")
    parser.add_argument("--pad", type=int, default=2, help="Feinscan-Radius um jeden Treffer")
    parser.add_argument("--block", default=BEDS)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--forceload", action="store_true")
    args = parser.parse_args()

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                      e["AIBRAIN_MC_RCON_PASSWORD"])
    probe = Probe(session)
    box = (args.x[0], args.y[0], args.z[0], args.x[1], args.y[1], args.z[1])
    try:
        if args.forceload:
            session.cmd(f"forceload add {args.x[0]} {args.z[0]} {args.x[1]} {args.z[1]}")
            print(f"forceload: {session.cmd('forceload query')}")
        hits = coarse(probe, box, args.step, args.block)
        cells = fine(probe, hits, args.pad, args.block) if hits else []
    finally:
        if args.forceload:
            session.cmd(f"forceload remove {args.x[0]} {args.z[0]} {args.x[1]} {args.z[1]}")
            print(f"forceload nachher: {session.cmd('forceload query')}")

    ys = sorted({c[1] for c in cells})
    result = {
        "block": args.block,
        "box": list(box),
        "step": args.step,
        "commands": probe.commands,
        "coarse_hits": [list(h) for h in hits],
        "cells": [list(c) for c in cells],
        "cell_count": len(cells),
        "y_levels": ys,
        "bbox": [min(c[0] for c in cells), min(c[1] for c in cells), min(c[2] for c in cells),
                 max(c[0] for c in cells), max(c[1] for c in cells), max(c[2] for c in cells)]
        if cells else None,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{args.block}: {len(hits)} Grobtreffer, {len(cells)} Zellen namentlich, "
              f"{probe.commands} Befehle, y-Ebenen {ys}")
        for cell in cells:
            print(f"  {cell[0]}/{cell[1]}/{cell[2]}")
    return 0 if cells else 1


if __name__ == "__main__":
    raise SystemExit(main())
