#!/usr/bin/env python3
"""Anmarsch zum Portal-Guss als exakte Grabzellen-Liste (nur RCON, nur lesend).

Warum: F-056/F-052 enden mit „~105-110 Grabbloecke" als Schaetzung. Der naechste
Client-Lauf soll nicht schaetzen, sondern eine Zellenliste abarbeiten. Dieses Skript
rechnet die vier Abschnitte aus der gemessenen Geometrie und prueft jede Zelle
vorher gegen die Welt (fest, kein Fluid):

  Schacht   x650, y29 -> y-54, Zickzack z-493/z-494, je Stufe Fuss + Kopf (2 hoch)
  Gang      x649 -> x641 auf z-492, y-54/-53 (2 hoch)
  Nische    3 Ebenen x640..x642, y-54..-50, z-493..-490 (4 breit x 5 hoch x 3 tief);
            Guss-Molde = Rahmen-Ebene x640, Aufstellraum x641/x642, Ruecken x639 = Fels
  Stand     x642/y-54/z-492 (im Aufstellraum, 2 Zellen vor der Molde — F-088)

Der Schacht-Fuss liegt heute bei `650/30/-493` (RCON air, F-052), die erste zu
grabende Stufe ist also y29. Jede Stufe hat eine Auflage (y-1) — die wird mitgeprueft.

    python3 scripts/portal_access.py --plan              # Zellen + Zaehlung, ohne Welt
    python3 scripts/portal_access.py --probe             # + RCON-Pruefung je Zelle
    python3 scripts/portal_access.py --probe --neighbors # + 6 Nachbarn je Zelle (Fluid)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SHAFT_Y_TOP, SHAFT_Y_BOTTOM = 29, -54
# 2x2-Spirale: je Stufe 1 Block tiefer, eine Spalte weiter im Quadrat. Ein 1-Block-
# Zickzack in einer Spalte frisst die Auflage der Stufe 2 tiefer (Test 05:2x) — hier
# liegt die naechste Stufe in einer *anderen* Spalte, die Auflage bleibt unberuehrt.
#
# F-059 (12.12. 05:30): das Quadrat x649..650 / z-493..-494 ist NICHT grabbar — 6
# Auflagen sind Luft (Hoelle bei y9, Kammer y-16..-24). Zwei Bloecke weiter westen
# (x647..648) ist der Abstieg gemessen sauber: 12.12. 05:40 je Variante 204 Zellen
# per RCON geprueft, 0 Fluid, 0 offene Auflagen; die 3 Luftzellen sind der schon
# offene Schachtfuss (648/29..30/-493, 648/29/-494), Auflage 648/28/-493 fest.
# Uebergang alt -> neu ist offen: 648/649 auf y29/y30 sind Luft, Boden y28 fest.
SHAFT_QUAD: tuple[tuple[int, int], ...] = ((648, -493), (648, -494), (647, -494), (647, -493))
CORRIDOR_Z = -492
CORRIDOR_Y: tuple[int, int] = (-54, -53)
CORRIDOR_X: tuple[int, int] = (649, 641)
# F-088 (12.12. 18:30): die 1 tiefe Nische x639 war hinter der Gangwand x640 und aus
# keiner Standzelle sichtbar (0/14). Der Guss braucht einen offenen Aufstellraum:
# Rahmen-Ebene x640 (Molde), x641 und x642 ausgehoehlt (Stand), Ruecken x639 bleibt Fels.
# Gemessen (Raymarch auf dem Grab-Plan): 14/14 Rahmenzellen sichtbar, reach max 4,04.
NICHE_PLANE, NICHE_Y0, NICHE_Z0 = 640, -54, -493
NICHE_WIDTH, NICHE_HEIGHT = 4, 5
NICHE_DEPTH = 3
STAND_CELL = (NICHE_PLANE + NICHE_DEPTH - 1, NICHE_Y0, NICHE_Z0 + 1)  # 642/-54/-492
# Kein Pfropfen mehr: zwischen Molde (x640) und Stand (x642) liegt der Aufstellraum
# x641; die Lava laeuft hoechstens dorthin, nicht in die Standzelle (F-080 bleibt
# insofern erfuellt, als der Stand nicht das Gangmaul ist).
PLUG_CELLS: tuple[tuple[int, int, int], ...] = ()
OUT = os.path.join(HERE, "..", "state", "portal-access-plan-2026-12-12.json")


def shaft_cells() -> list[tuple[int, int, int]]:
    """Zickzack-Abstieg, je Stufe 1 Block tiefer, 2 hoch ausgehoben."""
    cells: list[tuple[int, int, int]] = []
    for level, y in enumerate(range(SHAFT_Y_TOP, SHAFT_Y_BOTTOM - 1, -1)):
        x, z = SHAFT_QUAD[level % 4]
        cells.append((x, y, z))
        cells.append((x, y + 1, z))
    return cells


def corridor_cells() -> list[tuple[int, int, int]]:
    x_hi, x_lo = CORRIDOR_X
    y_lo, y_hi = CORRIDOR_Y
    return [(x, y, CORRIDOR_Z) for x in range(x_hi, x_lo - 1, -1) for y in (y_lo, y_hi)]


def niche_cells() -> list[tuple[int, int, int]]:
    """Guss-Molde + Aufstellraum: 4x5 je Ebene, NICHE_DEPTH Ebenen ab NICHE_PLANE."""
    return [(NICHE_PLANE + d, NICHE_Y0 + dy, NICHE_Z0 + dz)
            for d in range(NICHE_DEPTH) for dy in range(NICHE_HEIGHT) for dz in range(NICHE_WIDTH)]


def stand_cells() -> list[tuple[int, int, int]]:
    """Standzelle 2 hoch (Fuss + Kopf) im Aufstellraum; der Guss-Plan stellt den Bot hierher."""
    x, y, z = STAND_CELL
    return [(x, y, z), (x, y + 1, z)]


def plan() -> dict:
    """Alle Grabzellen, dedupliziert, in Bauordnung: Schacht -> Gang -> Nische."""
    sections = {"schacht": shaft_cells(), "gang": corridor_cells(),
                "nische": niche_cells(), "stand": stand_cells()}
    order: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for name in ("schacht", "gang", "nische", "stand"):
        for cell in sections[name]:
            if cell not in seen:
                seen.add(cell)
                order.append(cell)
    dig = set(order)
    supports = sorted({(x, y - 1, z) for x, y, z in order} - dig)
    niche_back = sorted({(NICHE_PLANE - 1, y, z) for _, y, z in niche_cells()})
    return {
        "sections": {k: {"count": len(v), "cells": [list(c) for c in v]} for k, v in sections.items()},
        "order": [list(c) for c in order],
        "total": len(order),
        "stand": list(STAND_CELL),
        "plug": [list(c) for c in PLUG_CELLS],
        "plug_note": "kein Pfropfen: Molde x640, Aufstellraum x641, Stand x642 (F-088)",
        "supports": [list(c) for c in supports],
        "support_count": len(supports),
        "niche_back": [list(c) for c in niche_back],
    }


def classify(session, cell) -> str:
    """'solid' | 'air' | 'water' | 'lava' — drei Abfragen pro Zelle, eine Verbindung."""
    x, y, z = cell
    for name in ("air", "water", "lava"):
        if session.cmd(f"execute if block {x} {y} {z} minecraft:{name} run time query gametime").startswith("The game time"):
            return name
    return "solid"


NEIGHBOURS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def split_air(air_cells) -> tuple[list, list]:
    """Trennt 'schon offen' (bestehender Schachtfuss) von 'Loch im Plan'.

    Nur die obersten beiden Ebenen duerfen offen sein — dort steht der Bot heute
    (`650/30/-493` war Luft, F-052) und der Anschluss zum bestehenden Schacht liegt.
    Jede Luftzelle tiefer ist eine Hoehle, in der die Spirale keinen Boden hat (F-059).
    """
    expected, unexpected = [], []
    for cell in air_cells:
        (expected if cell[1] >= SHAFT_Y_TOP - 1 else unexpected).append(cell)
    return expected, unexpected


def probe(p: dict, host: str, port: int, password: str, neighbours: bool = False) -> dict:
    from block_probe import Session

    session = Session(host, port, password)
    try:
        session.cmd("forceload add 636 -496 653 -489")
        solid, air, fluids = 0, [], []
        for cell in p["order"]:
            kind = classify(session, cell)
            if kind == "solid":
                solid += 1
            elif kind == "air":
                air.append(cell)
            else:
                fluids.append([cell, kind])
        bad_support = []
        for cell in p["supports"] + p["niche_back"]:
            kind = classify(session, cell)
            if kind in ("air", "water", "lava"):
                bad_support.append([cell, kind])
        fluid_neighbours: list[list] = []
        if neighbours:
            checked = set()
            for cell in p["order"]:
                x, y, z = cell
                for dx, dy, dz in NEIGHBOURS:
                    n = (x + dx, y + dy, z + dz)
                    if n in checked:
                        continue
                    checked.add(n)
                    kind = classify(session, n)
                    if kind in ("water", "lava"):
                        fluid_neighbours.append([list(n), kind])
        session.cmd("forceload remove 636 -496 653 -489")
        left = session.cmd("forceload query")
    finally:
        session.close()
    return {"solid": solid, "air": air, "fluids": fluids, "bad_support": bad_support,
            "fluid_neighbours": fluid_neighbours, "forceload_after": left.strip()}


def main() -> int:
    ap = argparse.ArgumentParser(description="Grabplan Anmarsch Portal-Guss (nur lesend).")
    ap.add_argument("--plan", action="store_true", help="Plan schreiben (ohne Welt)")
    ap.add_argument("--probe", action="store_true", help="Zellen per RCON pruefen")
    ap.add_argument("--neighbors", action="store_true", help="auch die 6 Nachbarn pruefen")
    ap.add_argument("--host", default=os.environ.get("AIBRAIN_MC_RCON_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("AIBRAIN_MC_RCON_PORT", "25575")))
    ap.add_argument("--password", default=os.environ.get("AIBRAIN_MC_RCON_PASSWORD", "aibrain-test"))
    a = ap.parse_args()

    p = plan()
    print(f"Schacht {p['sections']['schacht']['count']} | Gang {p['sections']['gang']['count']} | "
          f"Nische {p['sections']['nische']['count']} => gesamt {p['total']} Grabzellen, "
          f"{p['support_count']} Auflagezellen")
    if a.plan:
        with open(OUT, "w") as f:
            json.dump(p, f, indent=1)
        print(f"Plan: {os.path.relpath(OUT)}")
    if not a.probe:
        return 0

    res = probe(p, a.host, a.port, a.password, a.neighbors)
    p["probe"] = res
    with open(OUT, "w") as f:
        json.dump(p, f, indent=1)
    print(f"RCON: {res['solid']}/{p['total']} fest, {len(res['air'])} Luft, "
          f"{len(res['fluids'])} Fluid, {len(res['bad_support'])} Auflagen offen, "
          f"{len(res['fluid_neighbours'])} Fluid-Nachbarn; forceload danach: {res['forceload_after']}")
    for cell in res["air"][:5]:
        print("  Luft (schon offen?):", cell)
    for cell in res["fluids"][:5]:
        print("  FLUID:", cell)
    for cell in res["bad_support"][:5]:
        print("  AUFLAGE OFFEN:", cell)
    for cell in res["fluid_neighbours"][:5]:
        print("  FLUID-NACHBAR:", cell)
    ok = not res["fluids"] and not res["bad_support"] and not res["fluid_neighbours"]
    if not ok:
        print("ROT: Plan so nicht graben — Fluid/Auflage pruefen.")
        return 1
    expected, unexpected = split_air(res["air"])
    if unexpected:
        print(f"ROT: {len(unexpected)} Grabzellen sind Luft, obwohl sie Fels sein muessten "
              f"(Hoehle im Schacht) — Spirale versetzen oder Auflagen schliessen:")
        for cell in unexpected[:8]:
            print("  LOCH:", cell)
        return 1
    if expected:
        print(f"HINWEIS: {len(expected)} Zellen sind schon offen (bestehender Schachtfuss y>={SHAFT_Y_TOP - 1}).")
    print("GRUEN: alle Grabzellen fest, Auflagen tragen, kein Fluid am Weg.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
