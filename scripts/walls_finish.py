#!/usr/bin/env python3
"""Restliche Wandzellen schliessen — nur Mod-API (/goto, /mine, /place, /hotbar, /block).

Der Fehler aus dem 04:47-Lauf: /place scheitert, wenn der Bot in der Zielzelle
steht oder der Raycast die Nachbarzelle (Tuer/Block davor) trifft. Ein echter
Spieler stellt sich INS Haus, einen Block von der Wand weg, und setzt dann.

Dieses Skript geht deshalb vor jeder Zelle auf eine Stellposition im Hausinneren
(y63, ein Block within), raeumt Ranken per /mine weg und platziert danach.

  python3 scripts/walls_finish.py --dry-run
  python3 scripts/walls_finish.py --levels 64 65 66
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
RING_X = (674, 680)
RING_Z = (-494, -488)
DOOR = {(677, -488)}
PLANKS = "minecraft:jungle_planks"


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


def wait_detail(prefixes: tuple[str, ...], timeout: float = 30) -> str:
    end = time.time() + timeout
    detail = ""
    while time.time() < end:
        detail = str(state().get("detail") or "")
        if detail.startswith(prefixes):
            return detail
        time.sleep(0.3)
    return detail or "timeout"


def wait_idle(timeout: float = 40) -> bool:
    """Warten bis Goal-Pfad zu Ende ist (path 0, kein Goal mehr aktiv)."""
    end = time.time() + timeout
    while time.time() < end:
        st = state()
        if st.get("path") == 0 and not str(st.get("detail", "")).startswith(("goto", "walk to")):
            return True
        time.sleep(0.4)
    return False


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


def staging(x: int, z: int) -> tuple[int, int]:
    """Stellposition im Hausinneren, einen Block von der Wand weg, auf Boden y62."""
    if z == RING_Z[0]:          # Nordwand -> nach Sueden rein
        return x, z + 1
    if z == RING_Z[1]:          # Suedwand -> nach Norden rein
        return x, z - 1
    if x == RING_X[0]:          # Westwand -> nach Osten rein
        return x + 1, z
    return x - 1, z             # Ostwand


def goto_and_wait(x: int, z: int, y: int = 63) -> bool:
    call("/goto", x=x, y=y, z=z)
    wait_idle()
    st = state()
    pos = st.get("pos") or [0, 0, 0]
    dx, dz = abs(pos[0] - (x + 0.5)), abs(pos[2] - (z + 0.5))
    ok = dx <= 2.0 and dz <= 2.0
    print(f"  goto {x}/{y}/{z} -> pos {pos[0]:.1f}/{pos[1]:.1f}/{pos[2]:.1f} {'ok' if ok else 'WEIT'}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--levels", type=int, nargs="+", default=[64, 65, 66])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    cells = ring_cells()
    todo: list[tuple[int, int, int, str]] = []   # x, y, z, ist-Zustand
    for y in args.levels:
        for x, z in cells:
            if (x, z) in DOOR and y in (64, 65):
                continue
            here = block(x, y, z)
            if here == PLANKS:
                continue
            todo.append((x, y, z, here))
    print(f"[walls_finish] {len(todo)} offene Zellen auf Ebenen {args.levels}")
    for x, y, z, here in todo:
        print(f"  {x} {y} {z}  ist {here}  stand {staging(x, z)}")
    if args.dry_run or not todo:
        return 0

    if not call("/hotbar", item=PLANKS, slot=0).get("ok"):
        print("[walls_finish] Abbruch: Planks nicht in Hotbar")
        return 1

    ok = 0
    for x, y, z, here in todo:
        sx, sz = staging(x, z)
        print(f"\n[{x},{y},{z}] ist {here}; Stellposition {sx}/63/{sz}")
        # Ranke (oder Pflanzenrest) zuerst weg — Platzieren in belegte Zelle scheitert sonst.
        if here not in ("minecraft:air",):
            if not goto_and_wait(sx, sz):
                print("  Stellposition nicht erreicht, versuche trotzdem zu raeumen")
            call("/mine", x=x, y=y, z=z)
            wait_detail(("mined", "failed", "Halt", "stuck"), timeout=40)
            print(f"  raeumen -> {state().get('detail')} | jetzt {block(x, y, z)}")
        if not goto_and_wait(sx, sz):
            print("  WARNUNG: stehe nicht an der Stellposition")
        for attempt in (1, 2, 3):
            call("/place", x=x, y=y, z=z, item=PLANKS)
            detail = wait_detail(("placed", "failed", "no path", "stuck", "item not", "Halt"))
            got = block(x, y, z)
            print(f"  place #{attempt} -> {detail} | block={got}")
            if got == PLANKS:
                ok += 1
                break
            time.sleep(1.0)
    print(f"\n[walls_finish] gesetzt {ok}/{len(todo)}")
    return 0 if ok == len(todo) else 2


if __name__ == "__main__":
    raise SystemExit(main())
