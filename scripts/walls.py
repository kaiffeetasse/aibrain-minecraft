#!/usr/bin/env python3
"""Waende 3 hoch auf den 7x7-Ring setzen — nur Mod-API (/place, /hotbar, /block).

Ein echter Spieler baut Mauern von unten nach oben, Block fuer Block, und laesst
eine Tueroeffnung frei. Kein /setblock, kein /fill, kein GUI-Klick.

Beispiel:
  python3 scripts/walls.py --levels 64 65 66 --dry-run
  python3 scripts/walls.py --levels 64 65 66
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
# Haus 7x7 auf dem Fundament-Ring y63: x 674..680 / z -494..-488
RING_X = (674, 680)
RING_Z = (-494, -488)
# Tueroeffnung: Suedwand (z = -488), Mitte x = 677, zwei hoch
DOOR = [(677, -488)]


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}


def block(x: int, y: int, z: int) -> str:
    return str(call("/block", x=x, y=y, z=z).get("id") or "?")


def wait_detail(prefixes: tuple[str, ...], timeout: float = 20) -> str:
    end = time.time() + timeout
    detail = ""
    while time.time() < end:
        detail = str(call("/state").get("detail") or "")
        if detail.startswith(prefixes):
            return detail
        time.sleep(0.4)
    return detail or "timeout"


def ring_cells() -> list[tuple[int, int]]:
    x0, x1 = RING_X
    z0, z1 = RING_Z
    cells: list[tuple[int, int]] = []
    for x in range(x0, x1 + 1):
        cells.append((x, z0))
    for z in range(z0 + 1, z1 + 1):
        cells.append((x1, z))
    for x in range(x1 - 1, x0 - 1, -1):
        cells.append((x, z1))
    for z in range(z1 - 1, z0, -1):
        cells.append((x0, z))
    return cells


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--levels", type=int, nargs="+", default=[64, 65, 66])
    ap.add_argument("--item", default="minecraft:jungle_planks")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    cells = ring_cells()
    skipped = {(x, z) for x, z in DOOR}
    total = 0
    for y in args.levels:
        total += len([1 for x, z in cells if (x, z) not in skipped])
    print(f"[walls] {len(cells)} Zellen/Ebene, Ebenen {args.levels}, Tuer {DOOR}, gesamt {total}")

    if args.dry_run:
        for y in args.levels:
            for x, z in cells:
                mark = "TUER" if (x, z) in skipped and y in (64, 65) else block(x, y, z)
                print(f"  {x} {y} {z}  {mark}")
        return 0

    held = call("/hotbar", item=args.item, slot=0)
    print("[hotbar]", held)
    if not held.get("ok"):
        print("[walls] Abbruch: Planks nicht in der Hotbar")
        return 1

    done: list[tuple[int, int, int]] = []
    todo: list[tuple[int, int, int]] = []
    for y in args.levels:
        for x, z in cells:
            if (x, z) in skipped and y in (64, 65):
                continue
            here = block(x, y, z)
            if here == args.item:
                done.append((x, y, z))
                continue
            if here not in ("minecraft:air", "minecraft:short_grass", "minecraft:fern", "minecraft:vine"):
                print(f"  BLOCKIERT {x},{y},{z}: {here}")
                continue
            todo.append((x, y, z))

    print(f"[walls] {len(done)} schon da, {len(todo)} zu setzen")
    placed = 0
    for x, y, z in todo:
        call("/place", x=x, y=y, z=z, item=args.item)
        detail = wait_detail(("placed", "failed", "no path", "stuck", "item not", "Halt"))
        got = block(x, y, z)
        print(f"  {x},{y},{z} -> {detail} | block={got}")
        if got == args.item:
            placed += 1
        else:
            time.sleep(0.8)
            call("/place", x=x, y=y, z=z, item=args.item)
            detail = wait_detail(("placed", "failed", "no path", "stuck", "item not", "Halt"))
            got = block(x, y, z)
            print(f"  retry {x},{y},{z} -> {detail} | block={got}")
            if got == args.item:
                placed += 1

    print(f"\n[walls] gesetzt: {placed}/{len(todo)}")
    return 0 if placed == len(todo) else 2


if __name__ == "__main__":
    raise SystemExit(main())
