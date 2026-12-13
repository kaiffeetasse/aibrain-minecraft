#!/usr/bin/env python3
"""Eisen finden: Treppenschacht nach unten, Tunnel waagerecht, Erz per /mine.

Warum eigener Weg statt 1x1-Schacht: der 07:1x-Versuch fiel in sein eigenes Loch
und kam nicht heraus ("no path"). Deshalb 2-3 Bloecke hohe Stufen mit festem
Boden; der Pfad kann sie abwaerts laufen.

Sicherheit: vor jedem Abbau RCON-Check auf Wasser/Lava in der Zelle und in den
seitlichen Nachbarn (die 01:27-Wasserader kam von der Seite). Beweis ist nur
RCON (`execute if block … air` + `data get entity … Inventory`).

Usage:
  python3 scripts/iron_hunt.py --x 663 --z -476 --south 7 --tunnel 7
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import connector_target  # noqa: E402  (F-103)
import rcon as rconlib  # noqa: E402

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT

FLUIDS = ("water", "lava")


def api(path: str, **params) -> dict:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{BASE}{path}" + (f"?{query}" if query else "")
    with urllib.request.urlopen(url, timeout=25) as resp:
        return json.loads(resp.read().decode())


def state() -> dict:
    return api("/state")


def _env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


def rcon(command: str) -> str:
    env = _env()
    return rconlib.run(env["AIBRAIN_MC_RCON_HOST"], int(env["AIBRAIN_MC_RCON_PORT"]),
                       env["AIBRAIN_MC_RCON_PASSWORD"], command)


def is_block(x: int, y: int, z: int, block: str) -> bool:
    return "passed" in rcon(f"execute if block {x} {y} {z} minecraft:{block}")


def fluid_at(x: int, y: int, z: int) -> str | None:
    for f in FLUIDS:
        if is_block(x, y, z, f):
            return f
    return None


def pos() -> tuple[int, int, int]:
    p = state()["pos"]
    return int(p[0]), int(p[1]), int(p[2])


def walk(x: int, y: int, z: int, tol: float = 1.6, timeout: float = 120.0) -> bool:
    api("/goto", x=x, y=y, z=z)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1.5)
        try:
            px, py, pz = pos()
        except Exception:
            continue
        if abs(px - x) <= tol and abs(py - y) <= 2.2 and abs(pz - z) <= tol:
            return True
    return False


def mine(x: int, y: int, z: int, timeout: float = 30.0) -> bool:
    if is_block(x, y, z, "air"):
        return True
    api("/mine", x=x, y=y, z=z)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1.0)
        if is_block(x, y, z, "air"):
            return True
    return is_block(x, y, z, "air")


def ensure_pickaxe() -> bool:
    api("/hotbar", item="minecraft:stone_pickaxe")
    time.sleep(1.2)
    sel = rcon("data get entity SuperAnii SelectedItem")
    print("SelectedItem:", sel.strip())
    return "stone_pickaxe" in sel


def count_item(item: str) -> int:
    """Zaehlt ein Item im RCON-Inventar.

    Achtung: im NBT steht `count:` **vor** `id:` (z. B. `{count: 3, Slot: 14b,
    id: "minecraft:raw_iron"}`). Der alte Parser suchte count nach der id und
    las damit den count des naechsten Eintrags (07:55: 3 raw_iron als 1 gemeldet).
    """
    inv = rcon("data get entity SuperAnii Inventory")
    total = 0
    for entry in re.findall(r"\{[^{}]*\}", inv):
        if f'id: "{item}"' not in entry:
            continue
        m = re.search(r"count: (\d+)", entry)
        if m:
            total += int(m.group(1))
    return total


def clear_cell(x: int, y: int, z: int, height: int = 3) -> bool:
    """Mine feet..feet+height-1 in one column, mit Fluessigkeits-Guard."""
    for dy in range(height):
        f = fluid_at(x, y + dy, z)
        if f:
            print(f"  STOPPE: {f} in {x}/{y + dy}/{z}")
            return False
        for nx, nz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            f = fluid_at(x + nx, y + dy, z + nz)
            if f:
                print(f"  STOPPE: {f} neben {x}/{y + dy}/{z} -> {nx},{nz}")
                return False
    for dy in range(height):
        if not mine(x, y + dy, z):
            print(f"  Abbau fehlgeschlagen: {x}/{y + dy}/{z}")
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    connector_target.add_argument(parser)
    parser.add_argument("--x", type=int, default=663)
    parser.add_argument("--z", type=int, default=-476)
    parser.add_argument("--south", type=int, default=7)
    parser.add_argument("--tunnel", type=int, default=7)
    parser.add_argument("--target-y", type=int, default=57)
    args = parser.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()

    print("start pos", pos(), "health", state().get("health"))
    if not ensure_pickaxe():
        print("ABBRUCH: Spitzhacke nicht in der Hand")
        return 1

    sx, sz = args.x, args.z
    print("lauf zum einstieg", (sx, sz), walk(sx, 64, sz, tol=1.8, timeout=150))
    px, py, pz = pos()
    print("position", (px, py, pz))

    # Treppe: pro Schritt 1 nach Sueden und 1 tiefer.
    feet = py
    stair = []
    for i in range(1, args.south + 1):
        stair.append((sx, feet - i, sz - i))
    ok = True
    for (x, y, z) in stair:
        print(f"stufe {x}/{y}/{z}")
        if fluid_at(x, y - 1, z):
            print("  Boden ist Fluessigkeit -> Abbruch")
            ok = False
            break
        if not clear_cell(x, y, z):
            ok = False
            break
    if not ok:
        print("Treppe unvollstaendig")
        return 2

    # Tunnel waagerecht zurueck nach Norden auf Zielhoehe.
    ty = args.target_y
    tz0 = sz - args.south + 1
    tunnel = [(sx, ty, tz0 + k) for k in range(0, args.tunnel)]
    for (x, y, z) in tunnel:
        print(f"tunnel {x}/{y}/{z}")
        if not clear_cell(x, y, z, height=2):
            print("Tunnel unvollstaendig")
            return 3

    goal = (sx, ty, tunnel[-1][2])
    print("lauf zum tunnelende", goal, walk(*goal, tol=1.5, timeout=150))
    print("position", pos())

    if not ensure_pickaxe():
        print("ABBRUCH: Spitzhacke nicht in der Hand")
        return 1

    before = count_item("minecraft:raw_iron")
    print("raw_iron vorher:", before)
    ores = [(663, 57, -475), (663, 56, -475)]
    for (x, y, z) in ores:
        if is_block(x, y, z, "air"):
            print(f"erz {x}/{y}/{z} schon abgebaut")
            continue
        print(f"erz {x}/{y}/{z} -> mine", mine(x, y, z, timeout=40),
              "| air:", is_block(x, y, z, "air"))
    after = count_item("minecraft:raw_iron")
    print("raw_iron nachher:", after)
    print("inventar:", rcon("data get entity SuperAnii Inventory").strip()[:600])
    return 0 if after > before else 4


if __name__ == "__main__":
    raise SystemExit(main())
