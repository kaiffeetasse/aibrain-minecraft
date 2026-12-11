#!/usr/bin/env python3
"""Stollen-Profil vom Schachtfuß (650/-57/-493) bis zum Tiefensee (638..642 / y-58..-57).

Warum: F-052 verlangt einen trockenen Anmarsch zum Pool; die letzte Messung
(y29..y-57 im 3x3-Fenster) hat den Stollen nach Westen nicht abgedeckt.
Rein lesend (execute if block), forceload nur für die Dauer der Messung.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

X0, X1 = 636, 652
Z0, Z1 = 496, 488          # z -496 .. -488
Y0, Y1 = -59, -53


def main() -> int:
    ap = argparse.ArgumentParser(description="Stollen-Profil y-59..-53 zwischen Schacht und Tiefensee (nur lesend).")
    ap.add_argument("--run", action="store_true", help="Messung wirklich ausführen (115 s, 1.071 Zellen)")
    if not ap.parse_args().run:
        print("nur lesende Messung — mit --run starten")
        return 0
    e = dict(line.split("=", 1) for line in
             open(os.path.expanduser("~/.secrets/aibrain-mc.env")).read().splitlines() if "=" in line)
    s = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]), e["AIBRAIN_MC_RCON_PASSWORD"])
    t0 = time.time()
    grid = {}
    try:
        print(s.cmd(f"forceload add {X0} {-Z0} {X1} {-Z1}"))
        not_loaded = 0
        for y in range(Y0, Y1 + 1):
            for z in range(-Z0, -Z1 + 1):
                for x in range(X0, X1 + 1):
                    cell = "?"
                    for label, blk in (("air", "minecraft:air"), ("L0", "minecraft:lava[level=0]"),
                                       ("L", "minecraft:lava"), ("W", "minecraft:water")):
                        r = s.cmd(f"execute if block {x} {y} {z} {blk}")
                        if "not loaded" in r:
                            not_loaded += 1
                            continue
                        if "Test passed" in r:
                            cell = label
                            break
                    if cell == "?":
                        cell = "s"
                    grid[f"{x},{y},{z}"] = cell
        print(s.cmd(f"forceload remove {X0} {-Z0} {X1} {-Z1}"))
        print(s.cmd("forceload query"))
    finally:
        s.close()
    dt = time.time() - t0
    out = os.path.join(HERE, "..", "state", "corridor-profile-2026-12-12.json")
    with open(out, "w") as fh:
        json.dump({"window": [X0, X1, Y0, Y1, -Z0, -Z1], "cells": grid}, fh)
    print(f"{len(grid)} Zellen in {dt:.0f}s, 'not loaded': {not_loaded} -> {out}")

    for y in range(Y1, Y0 - 1, -1):
        print(f"--- y={y}   x {X0}..{X1} (Spalten) / z -{Z0}..-{Z1} (Zeilen)")
        print("        " + "".join(str(x % 10) for x in range(X0, X1 + 1)))
        for z in range(-Z0, -Z1 + 1):
            print(f"z={z:5d}  " + "".join(grid[f"{x},{y},{z}"] for x in range(X0, X1 + 1)))

    # Standplatzkandidaten: Luft, Boden fest und kein Fluid, Nachbar = Lavaquelle
    cands = []
    for key, cell in grid.items():
        if cell != "air":
            continue
        x, y, z = (int(v) for v in key.split(","))
        floor = grid.get(f"{x},{y - 1},{z}")
        if floor in (None, "air", "L", "L0", "W"):
            continue
        near = []
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
            if grid.get(f"{x + dx},{y + dy},{z + dz}") == "L0":
                near.append([x + dx, y + dy, z + dz])
        cands.append({"stand": [x, y, z], "floor": floor, "sources": near})
    print("\nStandplatzkandidaten (Luft + fester Boden):", len(cands))
    for c in cands:
        print(" ", c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
