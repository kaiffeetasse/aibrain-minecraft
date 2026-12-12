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

# F-064/LEARNINGS: in einem nicht geladenen Chunk antwortet jedes Prädikat leer — das sieht
# wie "kein Wasser" aus. Bedrock auf y=-64 gibt es in jedem geladenen Chunk, also ist das der
# Ladetest; er zählt nichts und ändert nichts.
BEDROCK_Y = -64


def chunk_key(x: int, z: int) -> tuple[int, int]:
    return x >> 4, z >> 4


def unloaded_chunks(session: Session, xs, zs) -> set[tuple[int, int]]:
    """Chunks ohne Bedrock auf y=-64 = nicht geladen (leere Antwort ist kein Beweis)."""
    keys = {(chunk_key(x, z), x, z) for x in xs for z in zs}
    probe_pos = {}
    for key, x, z in keys:
        probe_pos.setdefault(key, (x, z))
    gone = set()
    for key, (x, z) in probe_pos.items():
        wet, err = probe(session, x, BEDROCK_Y, z, "minecraft:bedrock")
        if err:
            raise SystemExit(f"RCON-Fehler beim Ladetest {x}/{BEDROCK_Y}/{z}: {err}")
        if not wet:
            gone.add(key)
    return gone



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


def mask(session: Session, xs, zs, y: int, levels: int, gone: set | None = None,
         above: int = 0) -> dict:
    gone = gone or set()
    grid = {}
    level_of = {}
    unknown = 0
    for z in zs:
        row = []
        for x in xs:
            if chunk_key(x, z) in gone:
                row.append("?")
                grid[f"{x},{z}"] = None
                unknown += 1
                continue
            wet = False
            wet_y = None
            err_seen = ""
            for yy in list(range(y - levels + 1, y + 1)) + list(range(y + 1, y + above + 1)):
                wet, err = probe(session, x, yy, z, "minecraft:water")
                if err:
                    err_seen = err
                    break
                if wet:
                    wet_y = yy
                    break
            if err_seen:
                raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err_seen}")
            row.append("~" if wet else "#")
            grid[f"{x},{z}"] = wet
            if wet_y is not None:
                level_of[f"{x},{z}"] = wet_y
        print(f"z={z:6d}  " + "".join(row))
    print("Zeile = z, Spalte = x " + f"({xs[0]}..{xs[-1]}), Wasser in y{y - levels + 1}..{y + above}; "
          "~ = Wasser, # = kein Wasser, ? = Chunk nicht geladen")
    return {"y": y, "levels": levels, "above": above, "xs": xs, "zs": zs, "water": grid,
            "wet_y": level_of,
            "wet": sum(1 for v in grid.values() if v), "unknown": unknown,
            "total": len(grid)}


def check_route(session: Session, pts, y: int, step: float, above: int = 2) -> int:
    """Prüft Wasser in einem Fenster um die Fußebene.

    F-069: Wasser nur auf ``y``/``y+1`` zu lesen war blind gegen erhöhte Teiche —
    ``608/−363`` hat seine Quelle auf **y64** (y63 fest) und fehlte im Befund.
    Geprüft wird deshalb ``y−1 … y+above``; Wasser über der Fußebene ist ein
    Hinweis (Fuß wird nass), kein Beweis für eine Brücke.
    """
    dots = walk_points(pts, step)
    gone = unloaded_chunks(session, [p[0] for p in dots], [p[1] for p in dots])
    if gone:
        print(f"FEHLER: {len(gone)} Chunk(s) entlang der Route nicht geladen — "
              "'trocken' wäre kein Beweis (forceload nötig).")
        return 2
    wet = []
    for x, z in dots:
        # Nur y und darüber: unter y−1 liegt fester Boden bzw. Höhlenwasser,
        # das den Weg nicht nass macht (gemessen 13:21: y61-Wasser an
        # 608/−304 u. a. sind unterirdische Taschen unter festem Boden).
        for yy in range(y, y + above + 1):
            is_wet, err = probe(session, x, yy, z, "minecraft:water")
            if err:
                raise SystemExit(f"RCON-Fehler bei {x}/{yy}/{z}: {err}")
            if is_wet:
                wet.append((x, yy, z))
                break
    foot = [w for w in wet if w[1] <= y + 1]
    high = [w for w in wet if w[1] > y + 1]
    print(f"{len(dots)} Punkte geprüft (y={y}..{y + above}), {len(wet)} nass "
          f"(davon {len(foot)} auf Fuß-/Kopfhöhe, {len(high)} darüber)")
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
    ap.add_argument("--above", type=int, default=2,
                    help="zusätzliche Ebenen über y mitprüfen (F-069: erhöhte Teiche; 0 = altes Verhalten)")
    ap.add_argument("--step", type=int, default=8)
    ap.add_argument("--route-step", type=float, default=4.0)
    ap.add_argument("--forceload", action="store_true",
                    help="Fenster für die Dauer der Messung laden (Pflicht für echte Abwesenheitsbeweise)")
    ap.add_argument("--json")
    args = ap.parse_args()
    if not args.mask and not args.route:
        return ap.error("--mask oder --route nötig")

    e = env()
    s = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                e["AIBRAIN_MC_RCON_PASSWORD"])
    loaded_window = None
    try:
        if args.forceload:
            if args.mask and args.x and args.z:
                loaded_window = (min(args.x), min(args.z), max(args.x), max(args.z))
            elif args.route:
                pts = parse_waypoints(args.route)
                pad = 16
                loaded_window = (min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad,
                                 max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad)
            if loaded_window:
                print(s.cmd(f"forceload add {loaded_window[0]} {loaded_window[1]} "
                            f"{loaded_window[2]} {loaded_window[3]}").strip())
        if args.mask:
            if not args.x or not args.z:
                return ap.error("--mask braucht --x und --z")
            xs, zs = cells(args.x[0], args.x[1], args.z[0], args.z[1], args.step)
            gone = unloaded_chunks(s, xs, zs)
            data = mask(s, xs, zs, args.y, args.levels, gone, above=args.above)
            if gone:
                print(f"WARNUNG: {len(gone)} Chunk(s) nicht geladen → "
                      f"{data['unknown']} Zellen als '?' markiert (kein Trocken-Beweis).")
            if args.json:
                with open(args.json, "w") as fh:
                    json.dump(data, fh, indent=1)
                print(f"Rohdaten: {args.json} ({data['wet']}/{data['total']} Wasser, "
                      f"{data['unknown']} unbekannt)")
        if args.route:
            return check_route(s, parse_waypoints(args.route), args.y, args.route_step,
                               above=args.above)
    finally:
        if loaded_window:
            s.cmd(f"forceload remove {loaded_window[0]} {loaded_window[1]} "
                  f"{loaded_window[2]} {loaded_window[3]}")
            print("forceload nachher: " + s.cmd("forceload query").strip())
        s.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
