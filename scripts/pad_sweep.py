#!/usr/bin/env python3
"""Pad-Räumung: restliche feste Bloecke in y63..y65 per Mod-/mine abtragen.

Kein /setblock, kein /fill. Goto nur kurz (8 s), danach direkt /mine aus Reichweite —
der A*-Goto bleibt in Blaettern haengen, /mine ab 4.5 Bloecken Distanz funktioniert.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
PASSABLE = {"minecraft:air", "minecraft:cave_air", "minecraft:short_grass",
            "minecraft:fern", "minecraft:water", "minecraft:dead_bush"}


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}


def bid(x, y, z):
    return call("/block", x=x, y=y, z=z).get("id", "?")


def pos():
    return call("/state").get("pos") or [0, 0, 0]


def dist(p, x, y, z):
    return ((p[0] - x) ** 2 + (p[1] - y) ** 2 + (p[2] - z) ** 2) ** 0.5


def main() -> int:
    x0, x1, z0, z1, floor = 673, 681, -495, -487, 62
    targets = []
    for y in range(floor + 1, floor + 4):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                b = bid(x, y, z)
                if b not in PASSABLE:
                    targets.append([x, y, z, b])
    targets.sort(key=lambda t: -t[1])
    print(len(targets), "Zielbloecke", flush=True)
    done = failed = 0
    for x, y, z, b in targets:
        if bid(x, y, z) in PASSABLE:
            done += 1
            continue
        got = False
        for _ in range(3):
            p = pos()
            if dist(p, x, y, z) > 4.4:
                # freie Nachbarzelle in Reichweite suchen und kurz hinlaufen
                call("/goto", x=x + 0.5, y=y, z=z + 0.5)
                deadline = time.time() + 8
                while time.time() < deadline:
                    if dist(pos(), x, y, z) <= 4.4:
                        break
                    time.sleep(0.4)
            call("/mine", x=x, y=y, z=z)
            deadline = time.time() + 8
            while time.time() < deadline:
                if bid(x, y, z) in PASSABLE:
                    got = True
                    break
                time.sleep(0.4)
            if got:
                break
            call("/stop")
            time.sleep(0.3)
        if got:
            done += 1
            print(f"ok   {x}/{y}/{z} {b}", flush=True)
        else:
            failed += 1
            print(f"FAIL {x}/{y}/{z} {b}", flush=True)
    print("done", done, "failed", failed, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
