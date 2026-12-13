#!/usr/bin/env python3
"""Läuft die gemessene Route Basis <-> Dorf ab (Bett holen / zurückbringen).

Steuerung nur über die Connector-API des laufenden Clients. Robust gegen die zwei
Fehler, die den ersten Lauf gekostet haben:

* **Tod/Respawn** — springt die Position weit, wird die Route am nächstgelegenen
  Wegpunkt neu aufgesetzt statt gegen „no path" zu laufen.
* **Pathfinder-Grenze** — antwortet `/goto` mit „no path", wird derselbe Abschnitt
  in kleineren Schritten (Halbierung) versucht; erst nach drei Fehlschlägen Abbruch.
* **Erfolg ist die Distanz** (F-127) — ein Wegpunkt gilt erst als erreicht, wenn der Bot
  ≤1,5 Bloecke von der Zellmitte steht; ein verfehlter Punkt macht den Lauf rot.

    python3 scripts/village_walk.py [--reverse] [--stride 6] [--port 18799]
                                    [--route state/route-*.json] [--budget 200]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTE = ROOT / "state" / "route-ground-base-village-2026-12-12.json"

# F-127: Ankunft ist die echte Distanz, nicht /state.path == 0. Der Bot stand 82 Bloecke
# vor dem Dorf, waehrend `path` schon 0 und `detail` ein "erreicht" war.
ARRIVE_RADIUS = 1.5      # horizontal, in Bloecken (Zellmitte = x+0.5 / z+0.5)
ARRIVE_HEIGHT = 2.0      # vertikal, Treppenstufen erlaubt



def call(port: int, path: str, timeout: float = 120.0) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as response:
        raw = response.read().decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


def log(message: str) -> None:
    print(time.strftime("[%H:%M:%S] ") + message, flush=True)


def position(port: int) -> tuple[float, float, float] | None:
    state = call(port, "/state", timeout=15)
    if not state.get("inGame"):
        return None
    px, py, pz = state.get("pos") or (0, 0, 0)
    return (px, py, pz)


def nearest_index(cells, pos) -> int:
    """Index der Route am nächsten zur Position — Grundlage für den Neustart nach Tod."""
    best, best_distance = 0, float("inf")
    for index, cell in enumerate(cells):
        distance = math.hypot(cell["x"] - pos[0], cell["z"] - pos[2])
        if distance < best_distance:
            best, best_distance = index, distance
    return best


def distance_to(pos, target) -> tuple[float, float]:
    """Horizontale Distanz zur Zellmitte und Hoehenunterschied zum Ziellevel."""
    horizontal = math.hypot(pos[0] - (target["x"] + 0.5), pos[2] - (target["z"] + 0.5))
    vertical = abs(pos[1] - target.get("level", 64))
    return horizontal, vertical


def walk_to(port: int, target, budget: float = 200.0) -> tuple[bool, str]:
    goal_y = target.get("level", 64)
    answer = call(port, f"/goto?x={target['x']}&y={goal_y}&z={target['z']}")
    if not answer.get("ok"):
        return False, f"goto abgelehnt: {answer}"
    deadline = time.time() + budget
    detail = ""
    horizontal, vertical = float("inf"), float("inf")
    while time.time() < deadline:
        time.sleep(3)
        state = call(port, "/state", timeout=15)
        detail = str(state.get("detail", ""))
        pos = state.get("pos")
        if pos:
            horizontal, vertical = distance_to(pos, target)
            # F-127: Erfolg nur bei echter Naehe — `path == 0` allein ist kein Beweis.
            if horizontal <= ARRIVE_RADIUS and vertical <= ARRIVE_HEIGHT:
                return True, f"Abstand {horizontal:.1f}/{vertical:.1f} ({detail[:40]})"
        if detail.startswith(("no path", "gave up", "stuck", "stopped short")):
            return False, detail
    return False, f"Zeitbudget weg, Abstand {horizontal:.0f} Bloecke ({detail[:60]})"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18799)
    parser.add_argument("--stride", type=int, default=6)
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--route", type=Path, default=ROUTE)
    parser.add_argument("--budget", type=float, default=200.0)
    args = parser.parse_args()

    cells = json.loads(args.route.read_text())["cells"]
    if args.reverse:
        cells = list(reversed(cells))

    index = 0
    misses = 0
    missed: list[str] = []
    last = None
    while index < len(cells):
        pos = position(args.port)
        if pos is None:
            log("Client nicht im Spiel — Abbruch")
            return 2
        if last and math.hypot(pos[0] - last[0], pos[2] - last[2]) > 40:
            index = nearest_index(cells, pos)
            log(f"Positionssprung (Tod/Respawn?) auf {pos[0]:.0f}/{pos[2]:.0f} — Neustart bei Zelle {index}")
        last = pos

        target = cells[min(index, len(cells) - 1)]
        moved, detail = walk_to(args.port, target, budget=args.budget)
        if moved:
            misses = 0
            log(f"{index}/{len(cells)} {target['x']},{target['z']} erreicht ({detail})")
            index += args.stride
            continue
        misses += 1
        missed.append(f"{target['x']},{target['z']}: {detail[:60]}")
        log(f"{index}/{len(cells)} {target['x']},{target['z']} verfehlt ({detail[:60]})")
        if misses <= 3:
            index += max(1, args.stride // 2)
            continue
        log(f"Route NICHT durch: Abbruch nach {len(missed)} verfehlten Wegpunkten")
        return 3
    # F-127: "Route durch" nur, wenn kein Wegpunkt verfehlt wurde — sonst stand der Bot
    # schon 82 Bloecke vor dem Dorf und das Skript meldete trotzdem Erfolg.
    if missed:
        log(f"Route NICHT durch: {len(missed)} Wegpunkt(e) verfehlt — {missed[0]}")
        return 3
    log(f"Route durch ({len(cells)} Zellen, jeder Wegpunkt <= {ARRIVE_RADIUS} Bloecke)")
    return 0



if __name__ == "__main__":
    sys.exit(main())
