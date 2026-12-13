#!/usr/bin/env python3
"""Beet anlegen: Pflanzen über einer Fläche abbauen, dann mit der Hacke eggen.

Warum: `/use` schickt einen echten Rechtsklick (`useItemOn`, Oberseite) — mit
Hacke in der Hand wird Gras/Erde zu Farmland. Vorher muss über jeder Zelle Luft
sein (Ranken/Kurzgras blockieren das Eggen serverseitig), deshalb werden die
Pflanzen per `/mine` abgeräumt. Beweis ist am Ende nur RCON:
`execute if block <x> <y> <z> minecraft:farmland`.

Usage:
  python3 scripts/farm.py --x 675 679 --z -484 -480 --y 63
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request

PLANTS = ("vine", "short_grass", "fern", "tall_grass")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import connector_target  # noqa: E402  (F-103)
import rcon as rconlib  # noqa: E402

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT


def api(path: str, **params) -> dict:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{BASE}{path}" + (f"?{query}" if query else "")
    with urllib.request.urlopen(url, timeout=20) as resp:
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


def mine_until_air(x: int, y: int, z: int, timeout: float = 20.0) -> bool:
    api("/mine", x=x, y=y, z=z)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1.0)
        if is_block(x, y, z, "air"):
            return True
        if state().get("detail", "").startswith("mined"):
            break
    return is_block(x, y, z, "air")


def goto_and_wait(x: int, y: int, z: int, tries: int = 15) -> bool:
    api("/goto", x=x, y=y, z=z)
    for _ in range(tries):
        time.sleep(2)
        if state().get("detail", "").startswith("arrived"):
            return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    connector_target.add_argument(parser)
    parser.add_argument("--x", nargs=2, type=int, required=True)
    parser.add_argument("--z", nargs=2, type=int, required=True)
    parser.add_argument("--y", type=int, default=63)
    parser.add_argument("--tool", default="minecraft:wooden_hoe")
    args = parser.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()
    x0, x1 = args.x
    z0, z1 = args.z
    y = args.y
    cells = [(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)]
    # Wasserzellen nicht eggen und nicht als Nachzügler anlaufen (sonst schwimmt der Bot).
    water = [(x, z) for (x, z) in cells if is_block(x, y, z, "water")]
    if water:
        print("wasser, wird übersprungen:", water)
        cells = [(x, z) for (x, z) in cells if (x, z) not in water]

    # 1. Pflanzen über der Fläche entfernen (Eggen braucht Luft darüber).
    for (x, z) in cells:
        plant = next((p for p in PLANTS if is_block(x, y + 1, z, p)), None)
        if plant:
            ok = mine_until_air(x, y + 1, z)
            print(f"pflanze {plant} {x}/{y + 1}/{z} -> {'air' if ok else 'NOCH DA'}")

    # 2. In die Mitte der Fläche laufen (Reichweite 4.47 deckt 5x5 ab).
    cx = (x0 + x1) // 2 if (x1 - x0) % 2 == 0 else None
    cz = (z0 + z1) // 2 if (z1 - z0) % 2 == 0 else None
    if cx is None or cz is None:
        cx, cz = cells[0]
    goto_and_wait(cx, y + 1, cz)
    print("position", state()["pos"])

    # 3. Werkzeug in die Hand — und serverseitig gegenprüfen (Hand-Item-Desync).
    print("hotbar:", api("/hotbar", item=args.tool))
    time.sleep(1)
    selected = rcon("data get entity SuperAnii SelectedItem")
    print("SelectedItem:", selected)
    if args.tool.split(":")[-1] not in selected:
        print("ABBRUCH: Werkzeug nicht in der Hand")
        return 1

    # 4. Eggen: alle Zellen aus der Mitte heraus.
    missing = []
    for (x, z) in cells:
        api("/use", x=x, y=y, z=z)
        time.sleep(0.35)
        if not is_block(x, y, z, "farmland"):
            missing.append((x, z))
    print("nicht farmland im ersten Durchgang:", missing)

    # 5. Nachzügler: erst hinlaufen, dann nochmal.
    for (x, z) in missing:
        goto_and_wait(x, y + 1, z)
        api("/use", x=x, y=y, z=z)
        time.sleep(0.5)

    good = sum(1 for (x, z) in cells if is_block(x, y, z, "farmland"))
    print(f"FARMLAND {good}/{len(cells)}")
    return 0 if good == len(cells) else 2


if __name__ == "__main__":
    raise SystemExit(main())
