#!/usr/bin/env python3
"""Lava-Quellenzensus per RCON (nur lesen, kein Schreiben).

Warum: F-044/F-050 — ein Obsidian-Rahmen braucht 10 **Quellen**
(`lava[level=0]`), nicht 10 Lavazellen; fliessende Lava ergibt mit Wasser
Bruchstein. Der erste Zensus (Nachtbau 22:05) fand im Fenster y -10..-6 genau
1 Quelle bei 25 Lavazellen. Dieses Skript sucht in einem grossen Volumen
hierarchisch: grobes Raster -> Feinscan um jeden Treffer -> Quellen-Zaehlung.

    python3 scripts/lava_sources.py --x 620 684 --z -500 -436 --y -60 -6 --step 3
    python3 scripts/lava_sources.py ... --json --forceload

Ausgabe je Pool: Lavazellen, Quellen mit Koordinate, y-Bereich, naechster
trockener Standplatz (Luft mit festem Boden und Luft darueber) neben einer
Quelle. Ohne Client (F-048) bleibt jede Pool-Aussage RCON-belegt, aber
unerreichbar bleibt unerreichbar — Erreichbarkeit entscheidet der Bot.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

LAVA = "minecraft:lava"
SOURCE = "minecraft:lava[level=0]"
NEIGHBOURS = ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))


def env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


class RconProbe:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.commands = 0

    def is_block(self, x: int, y: int, z: int, block: str) -> bool:
        self.commands += 1
        reply = self.session.cmd(f"execute if block {x} {y} {z} {block}")
        if "passed" in reply:
            return True
        if "failed" in reply:
            return False
        # "That position is not loaded" und alles andere ist KEIN Nein —
        # eine Abwesenheit ohne geladenen Chunk ist kein Beweis (LEARNINGS F-042).
        raise RuntimeError(f"unklare RCON-Antwort auf {x}/{y}/{z} {block}: {reply!r}")


def coarse_hits(probe, x0, x1, y0, y1, z0, z1, step):
    hits = []
    for y in range(y0, y1 + 1, step):
        for x in range(x0, x1 + 1, step):
            for z in range(z0, z1 + 1, step):
                if probe.is_block(x, y, z, LAVA):
                    hits.append((x, y, z))
    return hits


def boxes_around(hits, pad=2):
    boxes = []
    for x, y, z in hits:
        boxes.append((x - pad, y - 1, z - pad, x + pad, y + 1, z + pad))
    return boxes


def fine_cells(probe, boxes):
    cells = set()
    for bx0, by0, bz0, bx1, by1, bz1 in boxes:
        for y in range(by0, by1 + 1):
            for x in range(bx0, bx1 + 1):
                for z in range(bz0, bz1 + 1):
                    if (x, y, z) in cells:
                        continue
                    if probe.is_block(x, y, z, LAVA):
                        cells.add((x, y, z))
    return cells


def cluster(cells):
    remaining = set(cells)
    pools = []
    while remaining:
        start = remaining.pop()
        pool = {start}
        todo = [start]
        while todo:
            cx, cy, cz = todo.pop()
            for dx, dy, dz in NEIGHBOURS:
                n = (cx + dx, cy + dy, cz + dz)
                if n in remaining:
                    remaining.discard(n)
                    pool.add(n)
                    todo.append(n)
        pools.append(pool)
    return sorted(pools, key=len, reverse=True)


def classify(probe, pool):
    sources = sorted(cell for cell in pool if probe.is_block(*cell, SOURCE))
    return sources


def dry_stand(probe, sources):
    """Naechster Standplatz neben einer Quelle: Luft, fester Boden, Luft darueber."""
    for sx, sy, sz in sources:
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cx, cz = sx + dx, sz + dz
            if not probe.is_block(cx, sy, cz, "minecraft:air"):
                continue
            if probe.is_block(cx, sy + 1, cz, "minecraft:air") and not probe.is_block(
                    cx, sy - 1, cz, "minecraft:air"):
                return (cx, sy, cz)
    return None


def report_pool(index, pool, sources, stand):
    xs = [c[0] for c in pool]
    ys = [c[1] for c in pool]
    zs = [c[2] for c in pool]
    return {
        "pool": index,
        "lava_cells": len(pool),
        "sources": [list(s) for s in sources],
        "source_count": len(sources),
        "bbox": [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)],
        "stand": list(stand) if stand else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--x", nargs=2, type=int, required=True)
    parser.add_argument("--y", nargs=2, type=int, required=True)
    parser.add_argument("--z", nargs=2, type=int, required=True)
    parser.add_argument("--step", type=int, default=3, help="Rasterweite des Grobscans")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--forceload", action="store_true", help="Region laden und danach wieder freigeben")
    args = parser.parse_args()

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                      e["AIBRAIN_MC_RCON_PASSWORD"])
    probe = RconProbe(session)
    try:
        if args.forceload:
            session.cmd(f"forceload add {args.x[0]} {args.z[0]} {args.x[1]} {args.z[1]}")
        hits = coarse_hits(probe, args.x[0], args.x[1], args.y[0], args.y[1],
                           args.z[0], args.z[1], args.step)
        cells = fine_cells(probe, boxes_around(hits))
        pools = cluster(cells)
        results = []
        for i, pool in enumerate(pools, start=1):
            sources = classify(probe, pool)
            stand = dry_stand(probe, sources) if sources else None
            results.append(report_pool(i, pool, sources, stand))
        summary = {
            "region": {"x": args.x, "y": args.y, "z": args.z, "step": args.step},
            "coarse_hits": len(hits),
            "lava_cells": len(cells),
            "pools": results,
            "commands": probe.commands,
        }
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(f"Region x{args.x} y{args.y} z{args.z} step={args.step}: "
                  f"{len(hits)} Grobtreffer, {len(cells)} Lavazellen, {len(pools)} Pools "
                  f"({probe.commands} RCON-Befehle)")
            for r in results:
                print(f"Pool {r['pool']}: {r['lava_cells']} Lavazellen, "
                      f"{r['source_count']} Quellen, bbox {r['bbox']}, "
                      f"Standplatz {r['stand']}")
                for s in r["sources"]:
                    print(f"  Quelle {s[0]}/{s[1]}/{s[2]}")
        return 0
    finally:
        if args.forceload:
            session.cmd(f"forceload remove {args.x[0]} {args.z[0]} {args.x[1]} {args.z[1]}")
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
