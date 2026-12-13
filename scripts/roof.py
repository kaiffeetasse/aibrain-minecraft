#!/usr/bin/env python3
"""Flaches 7x7-Dach aus Dschungelbrettern auf y67 — nur Mod-API.

Bauordnung (aus 05:35-Lauf gelernt): erst der Ring ueber den Waenden (Auflage
= Wandplanks y66), dann Schicht fuer Schicht nach innen. Jede Zelle wird per
`execute if block` (RCON) bzw. /block geprueft; ohne Nachbarblock gaebe es
keine Klickflaeche fuer supportHit().

  python3 scripts/roof.py --dry-run
  python3 scripts/roof.py --level 67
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
X0, X1 = 674, 680
Z0, Z1 = -494, -488
Y = 67
PLANKS = "minecraft:jungle_planks"
FLOOR_Y = 63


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


def wait_idle(timeout: float = 45) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        st = state()
        if st.get("path") == 0 and not str(st.get("detail", "")).startswith(("goto", "walk to")):
            return True
        time.sleep(0.4)
    return False


def layer_cells(x0: int, x1: int, z0: int, z1: int) -> list[tuple[int, int]]:
    """Perimeter eines Rechtecks gegen den Uhrzeigersinn; bei 1x1 die Zelle selbst."""
    if x0 == x1 and z0 == z1:
        return [(x0, z0)]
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


def build_order() -> list[tuple[int, int]]:
    """Ring 7x7 -> 5x5 -> 3x3 -> Mitte; jede Zelle hat einen bereits gesetzten Nachbarn."""
    order: list[tuple[int, int]] = []
    for d in range(0, 3):
        order += layer_cells(X0 + d, X1 - d, Z0 + d, Z1 - d)
    order.append((677, -491))
    return order


def staging(x: int, z: int) -> tuple[int, int]:
    """Stellposition im Innenraum: aus der Wand heraus, innen direkt unter der Zelle.

    Nur orthogonale Schritte zur Mitte — diagonale Stellplaetze lagen im 06:2x-Lauf
    ausserhalb der 3.5-Reichweite des Mods (Platzieren lief dann in "no path").
    """
    sx = x + 1 if x == X0 else x - 1 if x == X1 else x
    sz = z + 1 if z == Z0 else z - 1 if z == Z1 else z
    return sx, sz


def eye_dist(px: float, py: float, pz: float, x: int, z: int) -> float:
    import math
    return math.sqrt((px - (x + 0.5)) ** 2 + (py + 1.62 - (Y + 0.5)) ** 2 + (pz - (z + 0.5)) ** 2)


def goto_and_wait(x: int, z: int) -> bool:
    """Eng an die Stellposition heranlaufen (<=0.7 Bloecke), sonst ist /place zu weit weg."""
    for attempt in (1, 2):
        call("/goto", x=x, y=FLOOR_Y, z=z)
        end = time.time() + 25
        while time.time() < end:
            st = state()
            p = st.get("pos") or [0, 0, 0]
            if abs(p[0] - (x + 0.5)) <= 0.7 and abs(p[2] - (z + 0.5)) <= 0.7 and st.get("path") == 0:
                return True
            time.sleep(0.5)
        p = state().get("pos") or [0, 0, 0]
        print(f"  goto {x}/{FLOOR_Y}/{z} Versuch {attempt} -> pos {p[0]:.1f}/{p[1]:.1f}/{p[2]:.1f}")
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    todo = [(x, z) for x, z in build_order() if block(x, Y, z) != PLANKS]
    print(f"[roof] {len(todo)} offene Zellen auf y{Y} (Reihenfolge Ring -> innen)")
    if args.dry_run or not todo:
        return 0

    if not call("/hotbar", item=PLANKS, slot=0).get("ok"):
        print("[roof] Abbruch: Planks nicht in Hotbar")
        return 1

    ok = 0
    for i, (x, z) in enumerate(todo, 1):
        sx, sz = staging(x, z)
        if block(x, Y, z) == PLANKS:
            ok += 1
            continue
        here = block(x, Y, z)
        if here not in ("minecraft:air", "minecraft:cave_air", "minecraft:vine"):
            print(f"  [{i}/{len(todo)}] {x}/{Y}/{z}: Zelle belegt mit {here} — uebersprungen")
            continue
        if not goto_and_wait(sx, sz):
            print(f"  [{i}/{len(todo)}] {x}/{Y}/{z}: Stellposition nicht erreicht")
        p = state().get("pos") or [0, 0, 0]
        d = eye_dist(p[0], p[1], p[2], x, z)
        if d > 3.45:
            print(f"  [{i}/{len(todo)}] {x}/{Y}/{z}: Abstand {d:.2f} > 3.45 — kein /place (Mod wuerde zum Dach pfaden)")
            continue
        if here == "minecraft:vine":
            call("/mine", x=x, y=Y, z=z)
            wait_detail(("mined", "failed"), timeout=25)
            if block(x, Y, z) != "minecraft:air":
                print(f"  [{i}/{len(todo)}] {x}/{Y}/{z}: Ranke nicht weg ({block(x, Y, z)})")
                continue
        for attempt in (1, 2, 3):
            call("/place", x=x, y=Y, z=z, item=PLANKS)
            detail = wait_detail(("placed", "failed", "no path", "stuck", "item not", "Halt"))
            got = block(x, Y, z)
            if got == PLANKS:
                ok += 1
                print(f"  [{i}/{len(todo)}] {x}/{Y}/{z} placed (Versuch {attempt})")
                break
            if attempt == 3:
                print(f"  [{i}/{len(todo)}] {x}/{Y}/{z} FAIL {detail} | dort {got}")
            time.sleep(1.0)
    print(f"[roof] gesetzt {ok}/{len(todo)}")
    return 0 if ok == len(todo) else 2


if __name__ == "__main__":
    raise SystemExit(main())
