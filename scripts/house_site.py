#!/usr/bin/env python3
"""Baustelle: Vegetation ueber dem Pad pruefen, Pad-Ebene herstellen, per RCON belegen.

Nur Mod-API (/block, /mine). Kein /setblock, kein /fill.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
import rcon  # noqa: E402  (F-128: RCON nur über rcon.run/target)
BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}


def block(x, y, z):
    return call("/block", x=x, y=y, z=z)


def state():
    return call("/state")


def rcon_send(commands: list[str]) -> list[str]:
    """Batch per RCON — über `rcon.run()`, damit der console_lock hält (F-128).

    Vorher baute diese Funktion ihren eigenen Socket und las Host/Port/Passwort
    aus dem Prozess-Env — an `rcon.target()` und damit am Lock vorbei.
    """
    host, port, password = rcon.target(rcon.env("AIBRAIN_MC_RCON_HOST", "AIBRAIN_RCON_HOST") or None)
    return [rcon.run(host, port, password, command) for command in commands]


# Nur wirklich durchquerbare Bloecke gelten als "frei". Blaetter, Staemme und
# Lianen sind fest bzw. blockieren Bewegung und muessen weg (Fehler vom 03:13-Lauf:
# Blaetter waren hier faelschlich als Vegetation gefiltert und blieben stehen).
PASSABLE = {"minecraft:air", "minecraft:cave_air", "minecraft:short_grass",
            "minecraft:fern", "minecraft:water", "minecraft:dead_bush"}
VEG = PASSABLE


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    x0, x1, z0, z1 = 673, 681, -495, -487
    floor = 62
    if mode == "list":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                ids = []
                for y in range(floor + 1, 69):
                    bid = block(x, y, z).get("id")
                    if bid not in VEG:
                        ids.append(f"{y}:{bid}")
                if ids:
                    print(x, z, ", ".join(ids))
        return 0
    if mode == "plan":
        targets = []
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                for y in range(floor + 1, floor + 4):
                    bid = block(x, y, z).get("id")
                    if bid not in VEG:
                        targets.append((x, y, z, bid))
        print(json.dumps(targets))
        print(len(targets), "Bloecke ueber Ebene", floor)
        return 0
    if mode == "dig":
        targets = []
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                for y in range(floor + 1, floor + 4):
                    bid = block(x, y, z).get("id")
                    if bid not in VEG:
                        targets.append([x, y, z, bid])
        # Erst Staemme faellen (Holz, und das Laub verfaellt dann von selbst),
        # danach von oben nach unten abtragen.
        targets.sort(key=lambda t: (0 if "log" in str(t[3]) else 1, -t[1]))
        print(len(targets), "Zielbloecke")
        done, failed = [], []
        for x, y, z, bid in targets:
            got = False
            for attempt in range(3):
                pos = state().get("pos") or [0, 0, 0]
                dist = ((pos[0] - x) ** 2 + (pos[1] - y) ** 2 + (pos[2] - z) ** 2) ** 0.5
                if dist > 4.0:
                    # nahe, trockene Stelle im Pad anlaufen
                    call("/goto", x=x + 0.5, y=y, z=z + 0.5)
                    time.sleep(0.5)
                    deadline = time.time() + 60
                    while time.time() < deadline:
                        p = state().get("pos") or [0, 0, 0]
                        if ((p[0] - x) ** 2 + (p[1] - y) ** 2 + (p[2] - z) ** 2) ** 0.5 <= 4.0:
                            break
                        time.sleep(1)
                call("/mine", x=x, y=y, z=z)
                limit = time.time() + 20
                while time.time() < limit:
                    if block(x, y, z).get("id") in VEG:
                        got = True
                        break
                    time.sleep(0.5)
                if got:
                    break
                print(f"  retry {attempt + 1} {x}/{y}/{z} ({bid})")
            (done if got else failed).append((x, y, z, bid))
            print(("ok   " if got else "FAIL ") + f"{x}/{y}/{z} {bid}")
        print("done", len(done), "failed", len(failed), failed)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
