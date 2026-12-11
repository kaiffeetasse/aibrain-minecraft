#!/usr/bin/env python3
"""Kleine Geländekarte per RCON — welche Zelle ist auf welchem y was?

Warum: `data get block` funktioniert nur für Block-Entities; für normales
Terrain bleibt nur `execute if block … <typ>`. 9×9×3 Zellen über eine einzige
RCON-Verbindung sind schnell, einzeln wären es hunderte Verbindungen.

Usage:
  python3 scripts/field_map.py --x 675 679 --z -482 -477 --y 62 64
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

TYPES = ("water", "grass_block", "dirt", "farmland", "coarse_dirt", "stone", "air")
SHORT = {"water": "~", "grass_block": "g", "dirt": "d", "farmland": "f",
         "coarse_dirt": "c", "stone": "s", "air": ".", "?": "?"}


def env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--x", nargs=2, type=int, required=True)
    parser.add_argument("--z", nargs=2, type=int, required=True)
    parser.add_argument("--y", nargs=2, type=int, required=True)
    args = parser.parse_args()
    e = env()
    s = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]), e["AIBRAIN_MC_RCON_PASSWORD"])
    try:
        for y in range(args.y[0], args.y[1] + 1):
            print(f"--- y={y}  x {args.x[0]}..{args.x[1]} (Spalten) / z {args.z[0]}..{args.z[1]} (Zeilen)")
            for z in range(args.z[0], args.z[1] + 1):
                row = []
                for x in range(args.x[0], args.x[1] + 1):
                    found = "?"
                    for t in TYPES:
                        if "passed" in s.cmd(f"execute if block {x} {y} {z} minecraft:{t}"):
                            found = t
                            break
                    row.append(SHORT.get(found, "?"))
                print(f"z={z:5d}  " + " ".join(row))
    finally:
        s.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
