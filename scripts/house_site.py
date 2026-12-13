#!/usr/bin/env python3
"""Baustelle: Vegetation ueber dem Pad pruefen, Pad-Ebene herstellen, per RCON belegen.

Nur Mod-API (/block, /mine). Kein /setblock, kein /fill.
"""
from __future__ import annotations

import json
import os
import socket
import struct
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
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
    host = os.environ.get("AIBRAIN_RCON_HOST", "100.72.111.97")
    port = int(os.environ.get("AIBRAIN_RCON_PORT", "25575"))
    password = os.environ.get("AIBRAIN_RCON_PASSWORD", "")
    if not password:
        env = os.path.expanduser("~/.secrets/aibrain-mc.env")
        if os.path.exists(env):
            for line in open(env):
                line = line.strip()
                if line.startswith(("AIBRAIN_RCON_PASSWORD=", "AIBRAIN_MC_RCON_PASSWORD=")):
                    password = line.split("=", 1)[1].strip().strip('"')
    out = []
    with socket.create_connection((host, port), timeout=10) as sock:
        sock.settimeout(10)

        def recv():
            raw = sock.recv(4)
            (length,) = struct.unpack("<i", raw)
            data = b""
            while len(data) < length:
                data += sock.recv(length - len(data))
            return data[8:-2].decode("utf-8", "replace")

        def pack(rid, typ, payload):
            body = struct.pack("<ii", rid, typ) + payload.encode() + b"\x00\x00"
            return struct.pack("<i", len(body)) + body

        sock.sendall(pack(1, 3, password))
        recv()
        for i, cmd in enumerate(commands, start=2):
            sock.sendall(pack(i, 2, cmd))
            out.append(recv())
    return out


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
