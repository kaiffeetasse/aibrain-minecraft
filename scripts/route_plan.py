#!/usr/bin/env python3
"""Wegpunkt-Plan aus Wasser-Masken (F-064) — ohne Client, nur aus den Masken-JSONs.

Warum: `route_mask.py` misst Wasser, aber die Wegwahl war bisher Handarbeit
(Dijkstra-Einzeiler im Scratch-Ordner, 12:20). Dieses Skript macht daraus einen
wiederholbaren Schritt: Masken laden, Dijkstra mit Wasserkosten rechnen, Wendepunkte
als `x,z;x,z;…`-String ausgeben, den `route_mask.py --route` Schritt 1 prüfen kann.

Wasserkosten sind Brückenblöcke, keine Verbotszone: der Plan darf eine Zelle als
Brücke führen (Stand 12:20: 5 nasse Zellen für den Dorf-Weg), aber nur so wenige wie
möglich. Ein Weg mit 0 nassen Zellen ist ein Landweg.

Usage:
  python3 scripts/route_plan.py --mask state/a.json --mask state/b.json \
      --start 672,-478 --target 576,0 --out state/route.txt
"""
from __future__ import annotations

import argparse
import heapq
import json
import math


def load_mask(path: str) -> dict[tuple[int, int], bool | None]:
    """Maske → {(x,z): nass|trocken|None}; `None` (unbekannter Chunk) wird nie Weg."""
    with open(path) as fh:
        data = json.load(fh)
    grid: dict[tuple[int, int], bool | None] = {}
    for key, wet in data["water"].items():
        x, z = (int(v) for v in key.split(","))
        grid[(x, z)] = wet
    return grid


def merge(grids: list[dict[tuple[int, int], bool | None]]) -> dict[tuple[int, int], bool]:
    """Vereinigung: nass gewinnt gegen trocken, unbekannt zählt nicht."""
    out: dict[tuple[int, int], bool] = {}
    for grid in grids:
        for cell, wet in grid.items():
            if wet is None:
                continue
            out[cell] = out.get(cell, False) or wet
    return out


def grid_steps(grid: dict[tuple[int, int], bool]) -> tuple[int, int]:
    """Abstand der Rasterzellen (1 bei Schritt-1-Masken, 2 bei Schritt-2-Masken).

    Ohne das findet Dijkstra mit ±1-Nachbarn in einer Schritt-2-Maske *keinen* Nachbarn
    und meldet „kein Weg\" — obwohl die Fläche zusammenhängt (Fehler 12.12. 12:35).
    """
    xs = sorted({x for x, _ in grid})
    zs = sorted({z for _, z in grid})

    def spacing(values: list[int]) -> int:
        diffs = [b - a for a, b in zip(values, values[1:]) if b != a]
        out = 0
        for d in diffs:
            out = math.gcd(out, abs(d))
        return out or 1

    return spacing(xs), spacing(zs)


def plan(grid: dict[tuple[int, int], bool], start: tuple[int, int],
         target: tuple[int, int], water_cost: int = 1) -> list[tuple[int, int]] | None:
    """Dijkstra über 4-Nachbarn im Rastermaß der Maske; Wasserzelle kostet ``water_cost``."""
    if start not in grid or target not in grid:
        missing = [p for p in (start, target) if p not in grid]
        raise ValueError(f"Start/Ziel nicht in der Maske: {missing}")
    sx, sz = grid_steps(grid)
    offsets = ((sx, 0), (-sx, 0), (0, sz), (0, -sz))
    dist = {start: 0}
    prev: dict[tuple[int, int], tuple[int, int]] = {}
    heap = [(0, start)]
    while heap:
        cost, cell = heapq.heappop(heap)
        if cell == target:
            break
        if cost > dist.get(cell, float("inf")):
            continue
        for dx, dz in offsets:
            nb = (cell[0] + dx, cell[1] + dz)
            if nb not in grid:
                continue
            step = water_cost if grid[nb] else 1
            new = cost + step
            if new < dist.get(nb, float("inf")):
                dist[nb] = new
                prev[nb] = cell
                heapq.heappush(heap, (new, nb))
    if target not in dist:
        return None
    path = [target]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def turns(path: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Nur Start, Richtungswechsel und Ziel — Eingabe für `--route`."""
    if len(path) < 3:
        return list(path)
    out = [path[0]]
    for i in range(1, len(path) - 1):
        ax, az = path[i - 1]
        bx, bz = path[i]
        cx, cz = path[i + 1]
        if (bx - ax, bz - az) != (cx - bx, cz - bz):
            out.append(path[i])
    out.append(path[-1])
    return out


def wet_cells(path: list[tuple[int, int]], grid: dict[tuple[int, int], bool]):
    return [p for p in path if grid.get(p)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mask", action="append", required=True)
    ap.add_argument("--start", required=True, help="x,z")
    ap.add_argument("--target", required=True, help="x,z")
    ap.add_argument("--water-cost", type=int, default=40,
                    help="Kosten je Wasserzelle (Brücke = 1 cobblestone, Umweg = 1 Schritt)")
    ap.add_argument("--out", help="Wegpunktdatei (x,z;x,z;…)")
    ap.add_argument("--all-waypoints", action="store_true",
                    help="jede Zelle statt nur Wendepunkte schreiben")
    args = ap.parse_args()

    grid = merge([load_mask(p) for p in args.mask])
    sx, sz = (int(v) for v in args.start.split(","))
    tx, tz = (int(v) for v in args.target.split(","))
    start = (sx, sz)
    target = (tx, tz)
    try:
        path = plan(grid, start, target, args.water_cost)
    except ValueError as exc:
        print(f"FEHLER: {exc}")
        return 2
    if path is None:
        print(f"KEIN WEG: {start} → {target} in {len(grid)} Zellen nicht verbunden")
        return 1
    wet = wet_cells(path, grid)
    print(f"Weg {start} → {target}: {len(path)} Zellen, {len(wet)} nass, "
          f"Kosten {sum(args.water_cost if grid[p] else 1 for p in path)}")
    print("Brücken (nass): " + ", ".join(f"{x}/{z}" for x, z in wet))
    pts = path if args.all_waypoints else turns(path)
    print(f"Wendepunkte: {len(pts)}")
    text = ";".join(f"{x},{z}" for x, z in pts)
    if args.out:
        with open(args.out, "w") as fh:
            fh.write(text + "\n")
        print(f"Rohdaten: {args.out}")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
