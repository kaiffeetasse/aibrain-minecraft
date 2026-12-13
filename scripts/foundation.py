#!/usr/bin/env python3
"""Fundament-Ring 7x7 aus Planks legen — nur Mod-API (/place, /hotbar, /block).

Ein echter Spieler legt den Ring ringsherum: an der Kante entlang, Block fuer
Block, jeder Block wird nachgeprueft. Kein /setblock, kein /fill, kein GUI-Klick.

Beispiel:
  python3 scripts/foundation.py --dry-run
  python3 scripts/foundation.py --y 63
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
# Pad A: Boden y62, 9x9 = x 673..681 / z -495..-487. Haus 7x7 liegt innen.
RING_X = (674, 680)
RING_Z = (-494, -488)


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}


def block(x: int, y: int, z: int) -> str:
    return str(call("/block", x=x, y=y, z=z).get("id") or "?")


def wait_detail(prefixes: tuple[str, ...], timeout: float = 25) -> str:
    end = time.time() + timeout
    detail = ""
    while time.time() < end:
        detail = str(call("/state").get("detail") or "")
        if detail.startswith(prefixes):
            return detail
        time.sleep(0.6)
    return detail or "timeout"


def ring_cells() -> list[tuple[int, int]]:
    """Rundgang: Nordkante -> Ost -> Sued -> West, ohne Ecken doppelt."""
    x0, x1 = RING_X
    z0, z1 = RING_Z
    cells: list[tuple[int, int]] = []
    for x in range(x0, x1 + 1):          # Norden
        cells.append((x, z0))
    for z in range(z0 + 1, z1 + 1):      # Osten
        cells.append((x1, z))
    for x in range(x1 - 1, x0 - 1, -1):  # Sueden
        cells.append((x, z1))
    for z in range(z1 - 1, z0, -1):      # Westen
        cells.append((x0, z))
    return cells


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--y", type=int, default=63, help="Ebene des Rings (Boden y62 + 1)")
    ap.add_argument("--item", default="minecraft:jungle_planks")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    cells = ring_cells()
    print(f"[ring] {len(cells)} Bloecke, Ebene y={args.y}, Item {args.item}")

    if args.dry_run:
        for x, z in cells:
            print(f"  {x} {args.y} {z}  ground={block(x, args.y - 1, z)} here={block(x, args.y, z)}")
        return 0

    held = call("/hotbar", item=args.item, slot=0)
    print("[hotbar]", held)
    if not held.get("ok"):
        print("[ring] Abbruch: Planks nicht in der Hotbar")
        return 1

    done: list[tuple[int, int]] = []
    failed: list[tuple[int, int, str]] = []
    for i, (x, z) in enumerate(cells, 1):
        here = block(x, args.y, z)
        if here == args.item:
            done.append((x, z))
            print(f"[{i}/{len(cells)}] {x},{args.y},{z} schon da")
            continue
        if here not in ("minecraft:air", "minecraft:short_grass", "minecraft:fern", "minecraft:vine"):
            failed.append((x, z, f"belegt: {here}"))
            print(f"[{i}/{len(cells)}] {x},{args.y},{z} BLOCKIERT ({here})")
            continue
        placed = False
        for attempt in (1, 2):
            call("/place", x=x, y=args.y, z=z, item=args.item)
            detail = wait_detail(("placed", "failed", "no path", "stuck", "item not"))
            got = block(x, args.y, z)
            print(f"[{i}/{len(cells)}] {x},{args.y},{z} -> {detail} | block={got}")
            if got == args.item:
                placed = True
                break
            if attempt == 1:
                time.sleep(1.0)
        if placed:
            done.append((x, z))
        else:
            failed.append((x, z, detail))
    print(f"\n[ring] gesetzt: {len(done)}/{len(cells)}")
    for x, z, why in failed:
        print(f"  OFFEN {x},{args.y},{z}: {why}")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
