#!/usr/bin/env python3
"""Boden im Haus legen — 5x5 Innenflaeche auf y63, nur Mod-API (/place, /block, /state, /goto).

Die harten Regeln (docs/HANDBUCH.md) verlangen einen gebauten Boden, nie Gras.
Ein echter Spieler stellt sich ins Haus, setzt Block fuer Block und tritt nicht in
die eigene Zielzelle. Dieses Skript bestellt die Zellen von der Tuer nach innen,
weicht aus, wenn der Bot in der Zielzelle steht, und prueft jede Zelle per /block.

  python3 scripts/floor.py --dry-run
  python3 scripts/floor.py
"""
from __future__ import annotations

import argparse
import json
import math
import time
import urllib.parse
import urllib.request
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
# Innenraum des Hauses 674..680 / -494..-488, Boden y63
X0, X1 = 675, 679
Z0, Z1 = -493, -489
Y = 63


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}


def block(x: int, y: int, z: int) -> str:
    return str(call("/block", x=x, y=y, z=z).get("id") or "?")


def state() -> dict:
    return call("/state")


def cells() -> list[tuple[int, int, int]]:
    out = [(x, Y, z) for z in range(Z1, Z0 - 1, -1) for x in range(X0, X1 + 1)]
    order = {c: i for i, c in enumerate(out)}
    return sorted(out, key=lambda c: order[c])


def feet(state_now: dict) -> tuple[int, int, int]:
    px, py, pz = state_now.get("pos") or [0, 0, 0]
    return math.floor(px), math.floor(py), math.floor(pz)


def wait_idle(timeout: float = 40) -> None:
    end = time.time() + timeout
    while time.time() < end:
        st = state()
        if st.get("path") == 0 and not str(st.get("detail", "")).startswith(("goto", "walk to")):
            return
        time.sleep(0.4)


def step_aside(target: tuple[int, int, int], item: str) -> None:
    """Geh auf eine schon solide Nachbarzelle im Innenraum (oder vor die Tuer)."""
    x, _, z = target
    options = [(x + 1, Y, z), (x - 1, Y, z), (x, Y, z + 1), (x, Y, z - 1),
               (677, Y, -488), (673, Y, -488), (677, 62, -487)]
    for ox, oy, oz in options:
        if not (X0 - 1 <= ox <= X1 + 1 and Z0 - 1 <= oz <= Z1 + 1) and (ox, oz) not in ((677, -488), (673, -488), (677, -487)):
            continue
        here = block(ox, oy, oz)
        floor = block(ox, oy - 1, oz)
        if here in ("minecraft:air",) and floor != "minecraft:air" and floor != "minecraft:water":
            call("/goto", x=ox, y=oy, z=oz)
            wait_idle(25)
            return
    call("/goto", x=673, y=Y, z=-488)
    wait_idle(25)


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--item", default="minecraft:jungle_planks")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    todo = cells()
    print(f"[floor] {len(todo)} Zellen y{Y}, Item {args.item}")
    if args.dry_run:
        for x, y, z in todo:
            print(f"  {x}/{y}/{z} = {block(x, y, z)}")
        return 0

    held = call("/hotbar", item=args.item, slot=0)
    print("[hotbar]", held)
    if not held.get("ok"):
        print("[floor] Abbruch: Item nicht in der Hotbar")
        return 1
    sel = str(call("/state").get("detail"))
    print("[state]", sel)

    placed = 0
    repl = {"minecraft:air", "minecraft:vine", "minecraft:short_grass", "minecraft:fern"}
    for x, y, z in todo:
        if block(x, y, z) == args.item:
            continue
        if block(x, y, z) not in repl:
            print(f"  {x},{y},{z} bleibt {block(x, y, z)} (Möbel)")
            continue
        for attempt in range(2):
            st = state()
            if feet(st) == (x, y, z):
                step_aside((x, y, z), args.item)
            res = call("/place", x=x, y=y, z=z, item=args.item)
            time.sleep(0.3)
            got = block(x, y, z)
            print(f"  {x},{y},{z} -> {res.get('detail', res)} | block={got}")
            if got == args.item:
                placed += 1
                break
            time.sleep(0.8)

    missing = [f"{x}/{y}/{z}" for x, y, z in todo if block(x, y, z) in repl]
    print(f"\n[floor] gesetzt {placed}, offen {len(missing)}: {missing[:8]}")
    return 0 if not missing else 2


if __name__ == "__main__":
    raise SystemExit(main())
