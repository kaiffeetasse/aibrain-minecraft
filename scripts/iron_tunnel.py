#!/usr/bin/env python3
"""Tunnel waagerecht weiterziehen und Erz abbauen (nutzt iron_hunt-Helfer).

Usage:
  python3 scripts/iron_tunnel.py --axis z --from -483 --to -493 --x 663 --y 57
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import iron_hunt as ih  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--axis", choices=("x", "z"), default="z")
    parser.add_argument("--from", dest="frm", type=int, required=True)
    parser.add_argument("--to", type=int, required=True)
    parser.add_argument("--x", type=int, default=663)
    parser.add_argument("--z", type=int, default=-484)
    parser.add_argument("--y", type=int, default=57)
    parser.add_argument("--ores", nargs="*", default=[])
    args = parser.parse_args()

    print("start", ih.pos())
    if not ih.ensure_pickaxe():
        print("ABBRUCH: Spitzhacke nicht in der Hand")
        return 1

    step = 1 if args.to >= args.frm else -1
    cells = []
    for v in range(args.frm, args.to + step, step):
        cells.append((args.x, args.y, v) if args.axis == "z" else (v, args.y, args.z))

    for (x, y, z) in cells:
        print(f"tunnel {x}/{y}/{z}", ih.clear_cell(x, y, z, height=2))

    # Laufen und Werkzeug erneut sichern.
    print("lauf", ih.walk(*cells[-1], tol=1.5, timeout=150), ih.pos())
    if not ih.ensure_pickaxe():
        print("ABBRUCH: Spitzhacke nicht in der Hand")
        return 1

    before = ih.count_item("minecraft:raw_iron")
    for spec in args.ores:
        x, y, z = (int(v) for v in spec.split(","))
        if ih.is_block(x, y, z, "air"):
            print(f"erz {x}/{y}/{z} schon air")
            continue
        print(f"erz {x}/{y}/{z} -> mine", ih.mine(x, y, z, timeout=40),
              "| air:", ih.is_block(x, y, z, "air"))
    after = ih.count_item("minecraft:raw_iron")
    print("raw_iron", before, "->", after)
    return 0 if after > before or not args.ores else 4


if __name__ == "__main__":
    raise SystemExit(main())
