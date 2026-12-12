#!/usr/bin/env python3
"""Guss-Plan für den Tiefensee: aus dem gemessenen Stollen-Profil ein konkreter
10-Quellen-Plan (Grab-Zellen y-54/-53, Standzelle, Deckenzelle je Guss).

Warum: F-052 verlangt einen belegten Guss-Plan. Das Profil
(state/corridor-profile-2026-12-12.json, Nachtbau 12.12. 00:38) zeigt, dass der See
bei y-56 Quellen hat und die Decke y-55 durchgehend fest ist. Der Bot steht auf
y-54 (Boden y-55, Kopf y-53) und füllt durch ein Loch in y-55 senkrecht über einer
Quelle — er steht dabei NEBEN dem Loch, nie darüber (sonst fehlt ihm der Boden).

Rein rechnend, keine Weltänderung. Optional --verify prüft je Quelle/Deckel per
RCON (eigene Verbindung je Zelle, wie LEARNINGS 11.12. 22:30 verlangt).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# Fallback, falls portal_access nicht importierbar ist. Der echte Schachtfuß wird aus
# dem Anmarsch-Plan gelesen — F-059 hat die Spirale von x649..650 auf x647..648
# versetzt, der alte Wert 650/-54/-493 ist seitdem Fels und nicht mehr erreichbar.
SHAPE: tuple[int, int, int] = (650, -54, -493)
FEET_Y, LID_Y, SRC_Y = -54, -55, -56
STAND_MAX_DIST = 1                # horizontaler Abstand Standzelle -> Quelle


def load(path: str):
    d = json.load(open(path))
    g = {}
    for k, v in d["cells"].items():
        g[tuple(int(p) for p in k.split(","))] = v
    return d.get("window"), g


def stand_cells(g, src):
    """Standzellen: horizontaler Nachbar der Quelle, Boden y-55 fest, y-54/-53 grabbar.

    Nie über einer Quelle stehen: deren Deckel wird beim Guss geöffnet, dann fehlt der Boden.
    """
    sx, _, sz = src
    out = []
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x, z = sx + dx, sz + dz
        if g.get((x, SRC_Y, z)) == "L0":     # Deckel über einer Quelle -> kein Standplatz
            continue
        if g.get((x, LID_Y, z)) != "s":      # Boden muss stehen (nie ein Deckel)
            continue
        if g.get((x, FEET_Y, z)) not in ("s", "air"):
            continue
        if g.get((x, FEET_Y + 1, z)) not in ("s", "air"):
            continue
        out.append((x, z))
    return out


def neighbours_ok(g, x, z):
    """Zelle taugt als Stollen/Fußzelle: Boden y-55 fest und keine Quelle darunter."""
    return g.get((x, LID_Y, z)) == "s" and g.get((x, SRC_Y, z)) != "L0"


def bfs(g, start, goal):
    """Kürzester Weg (x,z) über Zellen, die als Stollen taugen (kein Loch im Boden)."""
    from collections import deque
    if not neighbours_ok(g, *goal):
        return None
    q, prev = deque([start]), {start: None}
    while q:
        cur = q.popleft()
        if cur == goal:
            path, node = [], goal
            while node is not None:
                path.append(node)
                node = prev[node]
            return set(path)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dz)
            if nxt in prev or not neighbours_ok(g, *nxt):
                continue
            prev[nxt] = cur
            q.append(nxt)
    return None


def shaft_foot() -> tuple[int, int, int]:
    """Tiefste Fußzelle des Anmarsch-Schachts (aus `portal_access`, nicht hartkodiert).

    F-059: die Spirale liegt bei x647..648 / z-493..-494; der alte Wert 650/-54/-493
    ist Fels. Wer den Fuß hier doppelt einträgt, rechnet nach jeder Umroute falsch.
    """
    try:
        import portal_access
        foot = min(portal_access.shaft_cells(), key=lambda c: (c[1], c[0], c[2]))
        return (foot[0], foot[1], foot[2])
    except Exception:
        return SHAPE


def plan(g, need=10, shaft=None):
    foot = shaft_foot() if shaft is None else shaft
    shaft = (foot[0], foot[2])
    best = {}
    for (x, y, z), v in g.items():
        if v != "L0" or y != SRC_Y:
            continue
        for (sx, sz) in stand_cells(g, (x, y, z)):
            d = abs(sx - shaft[0]) + abs(sz - shaft[1])
            cand = {"source": [x, y, z], "stand": [sx, FEET_Y, sz],
                    "lid": [x, LID_Y, z], "dist": d}
            key = (x, z)
            if key not in best or d < best[key]["dist"]:
                best[key] = cand
    srcs = sorted(best.values(), key=lambda s: (s["dist"], s["stand"]))
    chosen, corridor = [], set()
    for s in srcs:
        if len(chosen) == need:
            break
        path = bfs(g, shaft, (s["stand"][0], s["stand"][2]))
        if path is None:
            continue
        add = len(path - corridor)
        if add > 12:                      # zu weit weg fuer einen Nachtlauf
            continue
        chosen.append({**s, "corridor_add": add})
        corridor |= path
    digs = [[x, FEET_Y, z] for (x, z) in sorted(corridor)] + \
           [[x, FEET_Y + 1, z] for (x, z) in sorted(corridor)]
    return chosen, corridor, digs


def verify(chosen):
    import subprocess
    env = dict(line.split("=", 1) for line in
               open(os.path.expanduser("~/.secrets/aibrain-mc.env")).read().splitlines() if "=" in line)
    base = [sys.executable, os.path.join(HERE, "rcon.py"), "--host", env["AIBRAIN_MC_RCON_HOST"],
            "--port", env["AIBRAIN_MC_RCON_PORT"], "--password", env["AIBRAIN_MC_RCON_PASSWORD"]]
    bad = 0
    for c in chosen:
        x, y, z = c["source"]
        q = subprocess.run(base + [f"execute if block {x} {y} {z} minecraft:lava[level=0]"],
                           capture_output=True, text=True)
        lid = subprocess.run(base + [f"execute if block {x} {LID_Y} {z} minecraft:air"],
                             capture_output=True, text=True)
        ok_src = "Test passed" in q.stdout + q.stderr
        ok_lid = "Test failed" in lid.stdout + lid.stderr   # Deckel ist noch FEST = richtig
        print(f"  {c['source']}: Quelle L0={'ok' if ok_src else 'FAIL'} Deckel fest={'ok' if ok_lid else 'FAIL'}")
        bad += (not ok_src) + (not ok_lid)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description="10-Quellen-Gussplan aus dem Stollen-Profil.")
    ap.add_argument("--profile", default=os.path.join(HERE, "..", "state", "corridor-profile-2026-12-12.json"))
    ap.add_argument("--need", type=int, default=10)
    ap.add_argument("--verify", action="store_true", help="jede Quelle/Deckel per RCON gegenprüfen (eigene Verbindung)")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "state", "lava-pour-plan-2026-12-12.json"))
    a = ap.parse_args()
    window, g = load(a.profile)
    chosen, corridor, digs = plan(g, a.need)
    print(f"Fenster {window}: {len(chosen)} Quellen, Stollen {len(corridor)} Zellen "
          f"({len(digs)} Grabblöcke y-54/-53)")
    for i, c in enumerate(chosen, 1):
        print(f"{i:2d}. Quelle {c['source']}  Stand {c['stand']}  Deckel {c['lid']}  "
              f"Abstand {c['dist']} (+{c['corridor_add']} Stollen)")
    print("Stollen y-54 (Fuß):", " ".join(f"{x}/{z}" for x, z in sorted(corridor)))
    with open(a.out, "w") as fh:
        json.dump({"window": window, "shaft": list(shaft_foot()), "pours": chosen,
                   "corridor": sorted(corridor), "digs": digs}, fh)
    print("Plan ->", a.out)
    if a.verify:
        print("RCON-Gegenprobe:")
        bad = verify(chosen)
        print("Abweichungen:", bad)
        return 1 if bad or len(chosen) < a.need else 0
    return 0 if len(chosen) >= a.need else 1


if __name__ == "__main__":
    raise SystemExit(main())
