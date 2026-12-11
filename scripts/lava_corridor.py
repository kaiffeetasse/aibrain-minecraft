#!/usr/bin/env python3
"""Zugang zum Tiefensee planen — Grab-Plan per RCON, ohne Client (F-051).

Warum: `lava_sources.py` hat 34 Lavaquellen bei `638…642 / y-58…-57 / z-494…-490`
gefunden, aber **keinen Standplatz** — der See ist von Stein umschlossen
(`stand: null`). Ohne Client (F-048) kann niemand graben; also wird der Weg
vorher *geplant und gegen die echte Welt geprueft*: dieses Skript liest das
Volumen per RCON, sucht per Dijkstra einen 2-hohen Gang von der Lufttasche
zur See-Kante, und gibt die Zellen in Grab-Reihenfolge aus.

Harte Regeln im Planer (aus den LEARNINGS):
* Fuss- und Kopfzelle muessen begehbar sein; **nie** Lava/Wasser als Fuss.
* Auflage unter der Fusszelle muss fest sein (sonst faellt der Bot).
* Eine Zelle wird **nicht** gegraben, wenn ein Nachbar Lava/Wasser ist —
  sonst laeuft der See in den Gang (F-043/F-046-Klasse).
* Jede Zelle kommt aus `execute if block`; „not loaded" ist ein Fehler,
  kein Nein (F-042).

    python3 scripts/lava_corridor.py                    # Standardfenster, echter RCON-Lauf
    python3 scripts/lava_corridor.py --json             # Plan als JSON
    python3 scripts/lava_corridor.py --goal-y -57 --reach 4
"""
from __future__ import annotations

import argparse
import heapq
import json
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

AIR_BLOCKS = ("minecraft:air", "minecraft:cave_air", "minecraft:void_air")
LAVA = "minecraft:lava"
SOURCE = "minecraft:lava[level=0]"
WATER = "minecraft:water"
NEIGHBOURS6 = ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))
NEIGHBOURS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


# ---------------------------------------------------------------- Welt lesen

class Probe:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.commands = 0
        self.grid: dict[tuple[int, int, int], str] = {}
        self.sources: set[tuple[int, int, int]] = set()

    def is_block(self, cell: tuple[int, int, int], block: str) -> bool:
        self.commands += 1
        x, y, z = cell
        reply = self.session.cmd(f"execute if block {x} {y} {z} {block}")
        if "passed" in reply:
            return True
        if "failed" in reply:
            return False
        raise RuntimeError(f"unklare RCON-Antwort auf {x}/{y}/{z} {block}: {reply!r}")

    def kind(self, cell: tuple[int, int, int]) -> str:
        if cell in self.grid:
            return self.grid[cell]
        if any(self.is_block(cell, block) for block in AIR_BLOCKS):
            kind = "air"
        elif self.is_block(cell, LAVA):
            if self.is_block(cell, SOURCE):
                self.sources.add(cell)
            kind = "lava"
        elif self.is_block(cell, WATER):
            kind = "water"
        else:
            kind = "solid"
        self.grid[cell] = kind
        return kind

    def load(self, x0, x1, y0, y1, z0, z1) -> None:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    self.kind((x, y, z))


# ---------------------------------------------------------------- Planer (rein)

def passable(kind: str) -> bool:
    """Begehbar: Luft, oder Stein, den wir wegschneiden (solid). Nie Fluid."""
    return kind in ("air", "solid")


def safe_to_dig(cell, grid) -> bool:
    """Feste Zelle, aber kein Durchbruch in Lava/Wasser (6-Nachbarn).

    Luft-Nachbarn sind normal (Hoehle) — nur Fluid-Nachbarn machen die Zelle
    ungrabbar, sonst laeuft der See in den Gang (F-043/F-046-Klasse).
    """
    if grid.get(cell) != "solid":
        return False
    x, y, z = cell
    return all(grid.get((x + dx, y + dy, z + dz)) not in ("lava", "water") for dx, dy, dz in NEIGHBOURS6)


def cell_cost(cell, grid) -> int:
    return 1 if grid.get(cell) == "air" else 4


def plan(grid, sources, starts, goal_y, reach=4, limit=20000, floor=None):
    """Dijkstra ueber (x,y,z)-Fusszellen. Rueckgabe: dict mit route/dig/stand.

    ``floor`` ist die tiefste erlaubte Fusshoehe — ohne sie gräbt sich der
    Planer Treppen nach unten, um Fluidsperren zu umgehen (im Test aufgefallen).
    """
    def stand_ok(cell) -> bool:
        x, y, z = cell
        if not passable(grid.get(cell, "?")) or grid.get(cell) == "?":
            return False
        if not passable(grid.get((x, y + 1, z), "?")):
            return False
        if grid.get((x, y - 1, z)) != "solid":
            return False
        if y != goal_y:
            return False
        return any(abs(sx - x) <= reach and abs(sz - z) <= reach and abs(sy - y) <= 1 for sx, sy, sz in sources)

    if floor is None:
        floor = goal_y
    heap = []
    dist = {}
    prev = {}
    for cell in starts:
        if cell[1] < floor:
            continue
        if not passable(grid.get(cell, "?")) or grid.get((cell[0], cell[1] - 1, cell[2])) != "solid":
            continue
        dist[cell] = 0
        heapq.heappush(heap, (0, cell))
    visited = 0
    while heap:
        cost, cell = heapq.heappop(heap)
        if cost > dist.get(cell, 1 << 30):
            continue
        visited += 1
        if visited > limit:
            return {"ok": False, "reason": f"Suchgrenze {limit} Zellen erreicht"}
        if stand_ok(cell):
            route = [cell]
            while route[-1] in prev:
                route.append(prev[route[-1]])
            route.reverse()
            dig = []
            for c in route:
                for y in (c[1], c[1] + 1):
                    target = (c[0], y, c[2])
                    if grid.get(target) == "solid" and target not in dig:
                        dig.append(target)
            return {"ok": True, "route": route, "dig": dig, "stand": cell, "cost": cost,
                    "stand_carved": grid.get(cell) == "solid"}
        x, y, z = cell
        for dx, dz in NEIGHBOURS4:
            for dy in (-1, 0, 1):
                nxt = (x + dx, y + dy, z + dz)
                if nxt[1] < floor:
                    continue
                kind = grid.get(nxt)
                if kind is None or not passable(kind):
                    continue
                if grid.get((nxt[0], nxt[1] + 1, nxt[2])) is None:
                    continue
                if not passable(grid[(nxt[0], nxt[1] + 1, nxt[2])]):
                    continue
                if grid.get((nxt[0], nxt[1] - 1, nxt[2])) != "solid":
                    continue
                # Beim Graben in eine feste Zelle: kein Durchbruch in Fluid
                for dig_cell in ((nxt[0], nxt[1], nxt[2]), (nxt[0], nxt[1] + 1, nxt[2])):
                    if grid.get(dig_cell) == "solid" and not safe_to_dig(dig_cell, grid):
                        break
                else:
                    step = cell_cost((nxt[0], nxt[1], nxt[2]), grid) + cell_cost(
                        (nxt[0], nxt[1] + 1, nxt[2]), grid)
                    new = cost + step
                    if new < dist.get(nxt, 1 << 30):
                        dist[nxt] = new
                        prev[nxt] = cell
                        heapq.heappush(heap, (new, nxt))
    return {"ok": False, "reason": "kein Weg (kein Trocken-Standplatz in Reichweite oder Gang blockiert)"}


def find_starts(grid, x0, x1, y0, y1, z0, z1):
    """Startzellen: echte Luft (nicht „solid") im Taschen-Fenster, fester Boden."""
    return sorted(c for c, k in grid.items()
                  if x0 <= c[0] <= x1 and y0 <= c[1] <= y1 and z0 <= c[2] <= z1
                  and k == "air" and grid.get((c[0], c[1] - 1, c[2])) == "solid")


# ---------------------------------------------------------------- CLI

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--x", nargs=2, type=int, default=[632, 645])
    parser.add_argument("--y", nargs=2, type=int, default=[-60, -52])
    parser.add_argument("--z", nargs=2, type=int, default=[-501, -486])
    parser.add_argument("--start-x", nargs=2, type=int, default=[634, 639])
    parser.add_argument("--start-y", nargs=2, type=int, default=[-54, -54])
    parser.add_argument("--start-z", nargs=2, type=int, default=[-501, -498])
    parser.add_argument("--goal-y", type=int, default=-55, help="Fusshoehe des Standplatzes (See-Spiegel)")
    parser.add_argument("--start-any", action="store_true",
                       help="Startzellen im ganzen Fenster suchen (Luft mit festem Boden)")
    parser.add_argument("--reach", type=int, default=4)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out", default="state/lava-corridor-plan.json")
    args = parser.parse_args()

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]), e["AIBRAIN_MC_RCON_PASSWORD"])
    probe = Probe(session)
    x0, x1 = args.x
    z0, z1 = args.z
    try:
        session.cmd(f"forceload add {x0} {z0} {x1} {z1}")
        probe.load(x0, x1, args.y[0], args.y[1], z0, z1)
    finally:
        session.cmd(f"forceload remove {x0} {z0} {x1} {z1}")
        query = session.cmd("forceload query")
        session.close()

    if args.start_any:
        starts = find_starts(probe.grid, x0, x1, args.y[0], args.y[1], z0, z1)
        lava_floor = sorted(c for c, k in probe.grid.items() if k == "air"
                            and probe.grid.get((c[0], c[1] - 1, c[2])) == "lava")
    else:
        starts = find_starts(probe.grid, *args.start_x, *args.start_y, *args.start_z)
        lava_floor = []
    result = plan(probe.grid, probe.sources, starts, args.goal_y, args.reach)
    result.update({"grid": [[x, y, z, k] for (x, y, z), k in sorted(probe.grid.items()) if k != "solid"],
                   "air_over_lava": lava_floor,
                   "boxes": {"x": args.x, "y": args.y, "z": args.z}, "commands": probe.commands,
                   "cells": len(probe.grid), "sources": sorted(probe.sources), "starts": starts,
                   "forceload_after": query.strip()})
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")

    if args.json:
        print(json.dumps(result, indent=1))
        return 0 if result["ok"] else 1
    print(f"Fenster x{x0}…{x1} / y{args.y[0]}…{args.y[1]} / z{z0}…{z1}: {len(probe.grid)} Zellen, "
          f"{probe.commands} Befehle, {len(probe.sources)} Lavaquellen, forceload: {query.strip()}")
    print(f"Startzellen: {len(starts)}   Luft ueber Lava (kein Standplatz): {len(lava_floor)}")
    if not result["ok"]:
        print(f"KEIN WEG: {result['reason']}")
        return 1
    print(f"Standplatz: {result['stand']}  (Kosten {result['cost']}, {len(result['dig'])} Bloecke zu graben)")
    print("Route (Fusszellen):")
    for i, c in enumerate(result["route"]):
        print(f"  {i:2d}. {c}")
    print("Grab-Reihenfolge (Fuss+Kopf, je Zelle 1x):")
    for c in result["dig"]:
        print(f"  {c}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
