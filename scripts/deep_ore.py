#!/usr/bin/env python3
"""Tiefes Erz holen: Stufen-Treppe + kurzer Tunnel zu festen Zielzellen, Erz per /mine.

Warum: 1x1-Schacht ist verboten (Bot faellt in sein eigenes Loch, "no path").
Deshalb 1 Block pro Stufe, 2 hoch, fester Boden; vor jedem Abbau RCON-Check auf
Wasser/Lava in der Zelle.

Usage:
  python3 scripts/deep_ore.py \
    --start 698 62 -430 \
    --stairs "698,62,-431;698,61,-432;698,60,-433;698,59,-434;698,58,-435;698,57,-436" \
    --tunnel "698,57,-435;698,57,-434;698,57,-433" \
    --ores "697,57,-433;697,56,-433" --item minecraft:raw_iron
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import connector_target  # noqa: E402  (F-103)
import rcon as rconlib  # noqa: E402

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT


def api(path: str, **params) -> dict:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{BASE}{path}" + (f"?{query}" if query else "")
    with urllib.request.urlopen(url, timeout=25) as resp:
        return json.loads(resp.read().decode())


def _env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


_ENV = _env()


def rcon(command: str) -> str:
    return rconlib.run(_ENV["AIBRAIN_MC_RCON_HOST"], int(_ENV["AIBRAIN_MC_RCON_PORT"]),
                       _ENV["AIBRAIN_MC_RCON_PASSWORD"], command)


def is_block(x, y, z, block) -> bool:
    return "passed" in rcon(f"execute if block {x} {y} {z} minecraft:{block}")


def kind(x, y, z) -> str:
    for b in ("air", "water", "lava"):
        if is_block(x, y, z, b):
            return b
    return "solid"


def pos():
    p = api("/state")["pos"]
    return int(p[0]), int(p[1]), int(p[2])


def walk(x, y, z, tol=1.6, timeout=180.0):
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


def mine(x, y, z, timeout=30.0):
    api("/mine", x=x, y=y, z=z)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1.0)
        if is_block(x, y, z, "air"):
            return True
    return False


def count_item(item: str) -> int:
    out = rcon("data get entity SuperAnii Inventory")
    total = 0
    # NBT: {count: 3, id: "minecraft:raw_iron", ...}
    for m in __import__("re").finditer(r'\{[^{}]*id:\s*"([^"]+)"[^{}]*\}', out):
        chunk = m.group(0)
        if m.group(1) != item:
            continue
        cm = __import__("re").search(r"count:\s*(\d+)", chunk)
        total += int(cm.group(1)) if cm else 1
    return total


def ensure_pickaxe():
    api("/hotbar", item="minecraft:stone_pickaxe", slot=0)
    sel = rcon("data get entity SuperAnii SelectedItem")
    return "stone_pickaxe" in sel or "wooden_pickaxe" in sel


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--start", required=True, help="x,y,z Standpunkt an der Oberflaeche")
    ap.add_argument("--stairs", required=True, help="x,y,z;x,y,z;...")
    ap.add_argument("--tunnel", default="")
    ap.add_argument("--ores", required=True)
    ap.add_argument("--item", default="minecraft:raw_iron")
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()

    sx, sy, sz = (int(v) for v in a.start.split(","))
    stairs = [tuple(int(v) for v in c.split(",")) for c in a.stairs.split(";") if c]
    tunnel = [tuple(int(v) for v in c.split(",")) for c in a.tunnel.split(";") if c]
    ores = [tuple(int(v) for v in c.split(",")) for c in a.ores.split(";") if c]

    print("start", pos())
    if not walk(sx, sy, sz, tol=1.8, timeout=300):
        print("WARN: Startpunkt nicht erreicht", pos())
    print("position", pos())

    cells = [(p, 2) for p in stairs] + [(p, 2) for p in tunnel]
    for (x, y, z), height in cells:
        below = kind(x, y - 1, z)
        here = kind(x, y, z)
        if below in ("water", "lava"):
            print(f"ABBRUCH Boden Fluid {x}/{y}/{z}")
            return 2
        if here in ("water", "lava"):
            print(f"ABBRUCH Zelle Fluid {x}/{y}/{z}")
            return 2
        # F-161: eine Lavaquelle auf GLEICHER y-Ebene neben der Zelle laeuft beim Abbau
        # sofort in die frische Zelle - der Bot steht eine Zelle darueber und stirbt.
        sides = [(x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1)]
        fluessig = [c for c in sides if kind(*c) in ("water", "lava")]
        if fluessig:
            print(f"ABBRUCH Seitenfluid {x}/{y}/{z} -> {fluessig}")
            return 2
        if here == "solid":
            print(f"haue {x}/{y}/{z} ->", mine(x, y, z))
        if height >= 2:
            up = kind(x, y + 1, z)
            if up == "solid" and not is_block(x, y + 1, z, "dirt") and not is_block(x, y + 1, z, "grass_block"):
                # F-165: die Kopfzelle ist der Deckel ueber der Laufzelle. Steht darueber (y+2,
                # inkl. Seiten) eine Lava-/Wasserquelle, laeuft sie nach dem Abbau sofort in den
                # Korridor und toetet den Bot, der eine Zelle weiter steht. Deckel dann stehen lassen.
                deckel = [(x, y + 2, z), (x + 1, y + 2, z), (x - 1, y + 2, z),
                          (x, y + 2, z + 1), (x, y + 2, z - 1)]
                nass = [(c, w) for c in deckel for w in (kind(*c),) if w in ("water", "lava")]
                if nass:
                    print(f"ABBRUCH Kopf-Fluid ueber {x}/{y+1}/{z} -> {nass}")
                    return 2
                print(f"  kopf {x}/{y+1}/{z} ->", mine(x, y + 1, z))
        px, py, pz = pos()
        if abs(px - x) > 2.2 or abs(pz - z) > 2.2:
            print("  nachruecken ->", walk(x, y, z, tol=1.4, timeout=90))

    last = (stairs + tunnel)[-1]
    print("lauf zum Ende", last, walk(*last, tol=1.4, timeout=180))

    if not ensure_pickaxe():
        print("ABBRUCH: Spitzhacke nicht in der Hand")
        return 1

    before = count_item(a.item)
    print(a.item, "vorher:", before)
    for (x, y, z) in ores:
        if is_block(x, y, z, "air"):
            print(f"erz {x}/{y}/{z} schon weg")
            continue
        print(f"erz {x}/{y}/{z} ->", mine(x, y, z, timeout=40), "| air:", is_block(x, y, z, "air"))
        walk(x, y, z, tol=1.0, timeout=60)  # Drop einsammeln
    after = count_item(a.item)
    print(a.item, "nachher:", after)
    print(rcon("data get entity SuperAnii Inventory")[:700])
    return 0 if after > before else 4


if __name__ == "__main__":
    raise SystemExit(main())
