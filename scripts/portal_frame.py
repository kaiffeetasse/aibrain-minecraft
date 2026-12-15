#!/usr/bin/env python3
"""Portalrahmen lesen und pruefen (nur RCON, kein Schreiben).

Ein Nether-Portal braucht einen Rahmen aus Obsidian, innen 2 breit x 3 hoch.
Die Ecken sind optional, also 10 Pflichtzellen (14 mit Ecken). Dieses Skript
zaehlt genau diese Zellen per `execute if block ... minecraft:obsidian` und
nennt jede fehlende Zelle mit Koordinate — der Beweis fuer den Portalrahmen (ROADMAP F-176).

    python3 scripts/portal_frame.py --origin 653 62 -470 --axis x
    python3 scripts/portal_frame.py --origin 653 62 -470 --axis x --portal --json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

FRAME_BLOCK = "minecraft:obsidian"
PORTAL_BLOCK = "minecraft:nether_portal"
DEFAULT_WIDTH = 2
DEFAULT_HEIGHT = 3


def frame_cells(origin, axis="x", width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT, corners=True):
    """Rahmenzellen des Portals. origin = untere linke Rahmenecke (x, y, z).

    axis="x": Rahmen liegt in der x/y-Ebene, axis="z": in der z/y-Ebene.
    corners=False laesst die 4 Ecken weg (Vanilla erlaubt das).
    """
    ox, oy, oz = origin
    cells = []
    for a in range(width + 2):
        for h in range(height + 2):
            inner = 1 <= a <= width and 1 <= h <= height
            if inner:
                continue
            corner = a in (0, width + 1) and h in (0, height + 1)
            if corner and not corners:
                continue
            cells.append((ox + a, oy + h, oz) if axis == "x" else (ox, oy + h, oz + a))
    return cells


def inner_cells(origin, axis="x", width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT):
    ox, oy, oz = origin
    cells = []
    for a in range(1, width + 1):
        for h in range(1, height + 1):
            cells.append((ox + a, oy + h, oz) if axis == "x" else (ox, oy + h, oz + a))
    return cells


def make_probe(password_env=None):
    """probe(x, y, z) -> True/False/None ueber scripts/rcon.py (None = unbekannt)."""

    def probe(cell, block):
        x, y, z = cell
        cmd = f"execute if block {x} {y} {z} {block}"
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(os.path.dirname(__file__), "rcon.py"), cmd],
                capture_output=True, text=True, timeout=25, env={**os.environ, **(password_env or {})},
            ).stdout
        except subprocess.TimeoutExpired:
            return None
        if "Test passed" in out:
            return True
        if "Test failed" in out:
            return False
        return None

    return probe


def evaluate(cells, probe, block=FRAME_BLOCK):
    """Zellen gegen den Pruefer auswerten -> (vorhanden, fehlend, unbekannt)."""
    present, missing, unknown = [], [], []
    for cell in cells:
        state = probe(cell, block)
        if state is True:
            present.append(cell)
        elif state is False:
            missing.append(cell)
        else:
            unknown.append(cell)
    return present, missing, unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description="Nether-Portalrahmen per RCON pruefen (nur lesen)")
    ap.add_argument("--origin", nargs=3, type=int, required=True,
                    metavar=("X", "Y", "Z"), help="untere linke Rahmenecke")
    ap.add_argument("--axis", choices=("x", "z"), default="x")
    ap.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    ap.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    ap.add_argument("--corners", action="store_true", help="Ecken mitzaehlen (14 statt 10 Zellen)")
    ap.add_argument("--portal", action="store_true", help="Innenzellen gegen nether_portal pruefen")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    cells = frame_cells(tuple(args.origin), args.axis, args.width, args.height, corners=args.corners)
    probe = make_probe()
    present, missing, unknown = evaluate(cells, probe)

    inner_block = None
    portal_ok = 0
    if args.portal:
        inner_list = inner_cells(tuple(args.origin), args.axis, args.width, args.height)
        p_in, m_in, u_in = evaluate(inner_list, probe, block=PORTAL_BLOCK)
        portal_ok = len(p_in)
        inner_block = {"cells": inner_list, "portal": p_in, "leer": m_in, "unbekannt": u_in}

    result = {
        "origin": list(args.origin),
        "axis": args.axis,
        "frame": {"soll": len(cells), "obsidian": present, "fehlt": missing, "unbekannt": unknown},
        "ok": not missing and not unknown,
    }
    if inner_block is not None:
        result["innen"] = inner_block
        result["portal_offen"] = portal_ok == len(inner_block["cells"])

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"Rahmen {args.origin} axis={args.axis}: "
              f"{len(present)}/{len(cells)} Obsidian, {len(missing)} fehlen, {len(unknown)} unbekannt")
        for cell in missing:
            print(f"  fehlt: {cell[0]}/{cell[1]}/{cell[2]}")
        for cell in unknown:
            print(f"  unbekannt (nicht geladen?): {cell[0]}/{cell[1]}/{cell[2]}")
        if args.portal:
            print(f"Innen: {portal_ok}/{len(inner_block['cells'])} nether_portal")
        print("RAHMEN OK" if result["ok"] else "RAHMEN UNVOLLSTAENDIG")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
