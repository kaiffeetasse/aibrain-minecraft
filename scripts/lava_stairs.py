#!/usr/bin/env python3
"""Treppe zur Lava-Quelle 650/28/-493 graben (BAUKASTEN §4 / F-006).

Warum: Obsidian entsteht nur an der Lava; der Stollen muss also von der Oberfläche
bis y30 reichen. 1 Block je Stufe, 2 hoch, Auflage je Stufe vor dem Schnitt per RCON
prüfen (LEARNINGS 11.12.: "Stufenschacht ohne Auflage ist kein Weg").

Aufruf:
  python3 scripts/lava_stairs.py --budget 420
Fortschritt: state/lava-stairs.json (Zellen in Reihenfolge, done=Index).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import connector_target  # noqa: E402  (F-103)
from block_probe import Session  # noqa: E402

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT

ENV = dict(line.split("=", 1) for line in open(os.path.expanduser("~/.secrets/aibrain-mc.env")).read().splitlines() if "=" in line)
PROGRESS = os.path.join(HERE, "..", "state", "lava-stairs.json")

START = (686, 66, -493)      # Fusszelle an der Oberflaeche (top=65 -> stehen auf y66)
END_X = 651                  # letzte Stufe: Fuss (651,31,-493), Auflage 651/30 Stein
TARGET = (650, 30, -493)     # Endkammer-Fusszelle direkt ueber der Lava-Quelle


def api(path: str, **params) -> dict:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{BASE}{path}" + (f"?{query}" if query else "")
    with __import__("urllib.request").request.urlopen(url, timeout=25) as resp:
        return json.loads(resp.read().decode())


def plan() -> list[tuple[int, int, int]]:
    cells = []
    x0, y0, z0 = START
    for i in range(0, x0 - END_X + 1):           # 686 -> 651, je 1 tiefer
        cells.append((x0 - i, y0 - i, z0))
    cells.append(TARGET)                          # (650,30,-493) -- Endkammer
    return cells


def main() -> int:
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--budget", type=float, default=420.0)
    ap.add_argument("--max-cells", type=int, default=0)
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()
    started = time.time()

    cells = plan()
    done = 0
    if os.path.exists(PROGRESS):
        try:
            done = int(json.load(open(PROGRESS)).get("done", 0))
        except Exception:
            done = 0
    print(f"Plan: {len(cells)} Zellen, Fortschritt {done}")

    sess = Session(ENV["AIBRAIN_MC_RCON_HOST"], int(ENV["AIBRAIN_MC_RCON_PORT"]), ENV["AIBRAIN_MC_RCON_PASSWORD"])

    def kind(x, y, z):
        for b in ("air", "water", "lava"):
            if "passed" in sess.cmd(f"execute if block {x} {y} {z} minecraft:{b}"):
                return b
        return "solid"

    def mine(x, y, z, timeout=30.0):
        api("/mine", x=x, y=y, z=z)
        deadline = time.time() + timeout
        while time.time() < deadline:
            time.sleep(0.8)
            if kind(x, y, z) == "air":
                return True
        return False

    def pos():
        p = api("/state")["pos"]
        return p

    try:
        for idx in range(done, len(cells)):
            x, y, z = cells[idx]
            left = a.budget - (time.time() - started)
            if left < 25 or (a.max_cells and idx - done >= a.max_cells):
                print(f"STOP nach {idx} Zellen, {left:.0f}s Budget übrig")
                break
            here = kind(x, y, z)
            below = kind(x, y - 1, z)
            if here in ("water", "lava") or below in ("water", "lava"):
                print(f"ABBRUCH Fluid bei {x}/{y}/{z} (hier={here}, unten={below})")
                break
            head = kind(x, y + 1, z)
            if head in ("water", "lava"):
                print(f"ABBRUCH Fluid im Kopfraum {x}/{y+1}/{z}")
                break
            if head == "solid":
                print(f"kopf {x}/{y+1}/{z} ->", mine(x, y + 1, z))
            if here == "solid":
                print(f"stufe {x}/{y}/{z} ->", mine(x, y, z))
            p = pos()
            if abs(p[0] - x) > 1.8 or abs(p[2] - z) > 1.8 or abs(p[1] - y) > 2.5:
                api("/goto", x=x, y=y, z=z)
                time.sleep(2.5)
                p = pos()
                if abs(p[0] - x) > 2.2 or abs(p[1] - y) > 3.0:
                    print(f"WARN: nicht an {x}/{y}/{z}, stehe {p[0]:.1f}/{p[1]:.1f}/{p[2]:.1f} (weiter offen)")
            done = idx + 1
            with open(PROGRESS, "w") as fh:
                json.dump({"done": done, "cells": [list(c) for c in cells], "ts": time.time()}, fh)
    finally:
        sess.close()
    print(f"done={done}/{len(cells)}  pos={pos()}  {time.time()-started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
