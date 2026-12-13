#!/usr/bin/env python3
"""Plant wheat_seeds on empty farmland cells (mod API only).

Puts wheat_seeds into hotbar slot 0 and right-clicks each empty cell top with
/use; verifies each planted block per RCON `execute if block ... minecraft:wheat`.

Usage: python3 scripts/plant_wheat.py --x 675 679 --z -481 -477 --y 63
"""
from __future__ import annotations

import argparse, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import connector_target  # noqa: E402  (F-103)
import rcon as rconlib  # noqa: E402

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT


def api(path: str, **params) -> dict:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{BASE}{path}" + (f"?{query}" if query else "")
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        return {"ok": False, "detail": str(e)}


def _env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


def rcon(command: str) -> str:
    env = _env()
    return rconlib.run(env["AIBRAIN_MC_RCON_HOST"], int(env["AIBRAIN_MC_RCON_PORT"]),
                       env["AIBRAIN_MC_RCON_PASSWORD"], command)


def is_wheat(x: int, y: int, z: int) -> bool:
    return "passed" in rcon(f"execute if block {x} {y} {z} minecraft:wheat")


def main() -> None:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--x", nargs=2, type=int, required=True)
    ap.add_argument("--z", nargs=2, type=int, required=True)
    ap.add_argument("--y", type=int, required=True)
    ap.add_argument("--water", default="", help="x,z of the water cell to skip")
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()
    water = tuple(int(v) for v in a.water.split(",")) if a.water else None

    hot = api("/hotbar", item="minecraft:wheat_seeds", slot=0)
    print("hotbar:", hot, flush=True)
    planted = 0
    tried = 0
    for x in range(a.x[0], a.x[1] + 1):
        for z in range(a.z[0], a.z[1] + 1):
            if water and (x, z) == water:
                continue
            if is_wheat(x, a.y + 1, z):
                print(f"{x}/{z}: schon Weizen", flush=True)
                continue
            res = api("/use", x=x, y=a.y, z=z)
            tried += 1
            time.sleep(0.8)
            ok = is_wheat(x, a.y + 1, z)
            planted += 1 if ok else 0
            print(f"use {x}/{a.y}/{z} -> {res} wheat={ok}", flush=True)
    print(f"ENDE: {planted} neu gepflanzt von {tried} Versuchen", flush=True)
    total = 0
    for x in range(a.x[0], a.x[1] + 1):
        for z in range(a.z[0], a.z[1] + 1):
            if water and (x, z) == water:
                continue
            total += 1 if is_wheat(x, a.y + 1, z) else 0
    print(f"Weizen im Beet: {total}/24", flush=True)


if __name__ == "__main__":
    main()
