#!/usr/bin/env python3
"""Wasser-Maske und Wegpunkt-Prüfung per RCON — ohne Client.

Warum: F-064 — die Bett-Route (F-063) ist als Luftlinie durch einen See blockiert.
Der Planer kann schwimmen, aber nicht aus dem Wasser klettern, also muss jeder
Wegpunkt auf dem Weg Land sein. Dieses Skript liest eine y-Ebene als Wasser/kein
Wasser-Raster (eine RCON-Verbindung) und prüft eine Wegpunktliste Segment für
Segment auf Wasser in Fuß- und Kopfzelle.

Usage:
  python3 scripts/route_mask.py --mask --x 600 700 --z -480 -380 --y 62 --step 8
  python3 scripts/route_mask.py --route "672,-480;660,-460;640,-430;600,-400"
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session, probe  # noqa: E402


def env() -> dict:
    path = os.path.expanduser("~/.secrets/aibrain-mc.env")
    return dict(line.split("=", 1) for line in open(path).read().splitlines() if "=" in line)


def cells(x1: int, x2: int, z1: int, z2: int, step: int):
    xs = list(range(x1, x2 + 1, step))
    if xs[-1] != x2:
        xs.append(x2)
    zs = list(range(z1, z2 + 1, step))
    if zs[-1] != z2:
        zs.append(z2)
    return xs, zs


def walk_points(waypoints: list[tuple[int, int]], step: float) -> list[tuple[int, int]]:
    """Punkte entlang der Wegpunktkette, höchstens ``step`` Blöcke auseinander."""
    out: list[tuple[int, int]] = [waypoints[0]]
    for (ax, az), (bx, bz) in zip(waypoints, waypoints[1:]):
        dist = max(abs(bx - ax), abs(bz - az))
        n = max(1, int(dist / step + 0.999))
        for i in range(1, n + 1):
            out.append((round(ax + (bx - ax) * i / n), round(az + (bz - az) * i / n)))
    dedup: list[tuple[int, int]] = []
    for p in out:
        if not dedup or dedup[-1] != p:
            dedup.append(p)
    return dedup


def parse_waypoints(text: str) -> list[tuple[int, int]]:
    pts = []
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        x, z = chunk.split(",")
        pts.append((int(x), int(z)))
    if len(pts) < 2:
        raise SystemExit("mindestens zwei Wegpunkte nötig: \"x,z;x,z\"")
    return pts


def mask(session: Session, xs, zs, y: int, levels: int) -> dict:
    grid = {}
    for z in zs:
        row = []
        for x in xs:
            wet = False
            err_seen = ""
            for yy in range(y - levels + 1, y + 1):
                wet, err = probe(session, x, yy, z, "minecraft:water")
                if err:
                    err_seen = err
                    break
                if wet:
                    break
            if err_seen:
                raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err_seen}")
            row.append("~" if wet else "#")
            grid[f"{x},{z}"] = wet
        print(f"z={z:6d}  " + "".join(row))
    print("Zeile = z, Spalte = x " + f"({xs[0]}..{xs[-1]}), Wasser in y{y - levels + 1}..{y}; "
          "~ = Wasser, # = kein Wasser")
    return {"y": y, "levels": levels, "xs": xs, "zs": zs, "water": grid,
            "wet": sum(1 for v in grid.values() if v), "total": len(grid)}


def check_route(session: Session, pts, y: int, step: float) -> int:
    dots = walk_points(pts, step)
    wet = []
    for x, z in dots:
        for yy in (y, y + 1):
            is_wet, err = probe(session, x, yy, z, "minecraft:water")
            if err:
                raise SystemExit(f"RCON-Fehler bei {x}/{yy}/{z}: {err}")
            if is_wet:
                wet.append((x, yy, z))
                break
    print(f"{len(dots)} Punkte geprüft (y={y}/{y + 1}), {len(wet)} nass")
    for x, yy, z in wet[:20]:
        print(f"  Wasser bei {x}/{yy}/{z}")
    return 0 if not wet else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mask", action="store_true")
    ap.add_argument("--route")
    ap.add_argument("--x", nargs=2, type=int)
    ap.add_argument("--z", nargs=2, type=int)
    ap.add_argument("--y", type=int, default=62)
    ap.add_argument("--levels", type=int, default=4,
                    help="y-Ebenen y-levels+1 … y je Zelle prüfen (Standard 4 = y59..y62)")
    ap.add_argument("--step", type=int, default=8)
    ap.add_argument("--route-step", type=float, default=4.0)
    ap.add_argument("--json")
    args = ap.parse_args()
    if not args.mask and not args.route:
        return ap.error("--mask oder --route nötig")

    e = env()
    s = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                e["AIBRAIN_MC_RCON_PASSWORD"])
    try:
        if args.mask:
            if not args.x or not args.z:
                return ap.error("--mask braucht --x und --z")
            xs, zs = cells(args.x[0], args.x[1], args.z[0], args.z[1], args.step)
            data = mask(s, xs, zs, args.y, args.levels)
            if args.json:
                with open(args.json, "w") as fh:
                    json.dump(data, fh, indent=1)
                print(f"Rohdaten: {args.json} ({data['wet']}/{data['total']} Wasser)")
        if args.route:
            return check_route(s, parse_waypoints(args.route), args.y, args.route_step)
    finally:
        s.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
