#!/usr/bin/env python3
"""Portal-Standort im Fels vermessen und abnehmen (nur RCON, nur lesend).

Warum: F-050/F-052 haben 10 Lavaquellen bei y-56 belegt, F-056 zeigt, dass 10 Eimer
(30 Eisen) oder 10 Pendelfahrten ueber 85 Bloecke fehlen. Der billigste Weg ist ein
Portal **im Stollen**: Nische 4x5x1 in eine massive Wand schlagen, je Rahmenzelle
eine Kelle Lava (Abstand 1-2 Bloecke statt 85), Wasser drueber -> Obsidian.

Dieses Skript beantwortet die eine offene Geometrie-Frage: gibt es an der Stelle
eine massive Wand mit 4x5-Flaeche, festem Ruecken (1 Block dahinter), fester Sohle
im Gang davor und ohne Fluid in der Naesse? Es schreibt **nichts** in die Welt.

Zellen-Codes im Profil: `s` fest, `a` Luft, `L0` Lavaquelle, `L` fliessende Lava,
`W` Wasser, `?` nicht geladen.

    python3 scripts/portal_site.py --probe            # Messung + Abnahme (Default-Fenster)
    python3 scripts/portal_site.py --probe --x 637 642 --y -55 -49 --z -494 -489
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session  # noqa: E402

# Default-Kandidat: Westwand des geplanten Guss-Stollens (pour_plan 00:52),
# Rahmen in der Ebene x=639, 4 breit (z-493..-490), 5 hoch (y-54..-50).
DEFAULT = dict(axis="x", plane=639, z0=-493, y0=-54)
PROFILE = os.path.join(HERE, "..", "state", "portal-site-2026-12-12.json")


def frame_cells(axis: str, plane: int, z0: int, y0: int, corners: bool = True) -> list[tuple[int, int, int]]:
    """14 Rahmenzellen (4 breit x 5 hoch, Ecken inklusive) in einer senkrechten Ebene."""
    if axis != "x":
        raise ValueError("nur axis=x unterstuetzt")
    cells = []
    for dz in range(4):
        for dy in range(5):
            edge = dy in (0, 4) or dz in (0, 3)
            if edge:
                cells.append((plane, y0 + dy, z0 + dz))
    if not corners:
        cells = [c for c in cells if not ((c[1] in (y0, y0 + 4)) and (c[2] in (z0, z0 + 3)))]
    return cells


def interior_cells(axis: str, plane: int, z0: int, y0: int) -> list[tuple[int, int, int]]:
    return [(plane, y0 + dy, z0 + dz) for dy in (1, 2, 3) for dz in (1, 2)]


def pour_plan(axis: str, plane: int, z0: int, y0: int, sealed: bool = True) -> dict:
    """Reihenfolge fuer den Guss: unten -> Seiten -> oben, je Zelle Standzelle im Gang.

    F-080 (12.12. 15:35): Die alte Standzelle (plane+1, y0, z0+1) ist *das Gangmaul* —
    `portal_access.corridor_cells()` graebt genau diese Zelle aus. Damit ist die
    Nischenfront dort offen: Lava aus der Zelle davor laeuft in die Standzelle des Bots.
    `sealed=True` stellt den Bot eine Zelle weiter oestlich (plane+2) und laesst das
    Gangmaul als **Pfropfen** stehen; er wird erst nach dem Guss geoeffnet.
    """
    frame = frame_cells(axis, plane, z0, y0)
    order = sorted(frame, key=lambda c: (c[1], c[2]))
    stand = (plane + 2 if sealed else plane + 1, y0, z0 + 1)
    plug = [(plane + 1, y0, z0 + 1), (plane + 1, y0 + 1, z0 + 1)] if sealed else []
    steps = [{"frame": list(c), "stand": list(stand),
              "reach": round(((c[0] + 0.5 - (stand[0] + 0.5)) ** 2
                              + (c[1] + 0.5 - (stand[1] + 1.62)) ** 2
                              + (c[2] + 0.5 - (stand[2] + 0.5)) ** 2) ** 0.5, 2)}
             for c in order]
    carve = [(plane, y0 + dy, z0 + dz) for dy in range(5) for dz in range(4)]
    return {"plane": plane, "z0": z0, "y0": y0, "stand": list(stand), "sealed": sealed,
            "plug": [list(c) for c in plug], "open_after": [list(c) for c in plug],
            "carve": [list(c) for c in carve], "steps": steps}


def evaluate(cells: dict[str, str], axis: str, plane: int, z0: int, y0: int) -> dict:
    """Reine Auswertung eines Profils (testbar ohne Welt)."""
    def at(x: int, y: int, z: int) -> str:
        return cells.get(f"{x},{y},{z}", "?")

    frame = frame_cells(axis, plane, z0, y0)
    inside = interior_cells(axis, plane, z0, y0)
    back = [(x - 1, y, z) for x, y, z in frame + inside]
    front = [(x + 1, y, z) for x, y, z in frame + inside]
    floor = [(x, y0 - 1, z) for x in (plane + 1, plane + 2) for z in range(z0, z0 + 4)]
    problems = []
    for name, group, want in (("Rahmen", frame, "s"), ("Innenraum", inside, "s"),
                              ("Ruecken", back, "s"), ("Front", front, "s"), ("Sohle", floor, "s")):
        bad = [(c, at(*c)) for c in group if at(*c) != want]
        if bad:
            problems.append(f"{name}: {len(bad)}/{len(group)} nicht fest, z. B. {bad[:3]}")
    fluids = [k for k, v in cells.items() if v in ("L0", "L", "W")]
    if fluids:
        problems.append(f"Fluid im Fenster: {len(fluids)} Zellen, z. B. {fluids[:3]}")
    return {
        "frame": frame, "interior": inside, "problems": problems,
        "ok": not problems, "cell_count": len(cells),
    }


EYE_HEIGHT = 1.62


def eye_of(stand: tuple[int, int, int]) -> tuple[float, float, float]:
    return (stand[0] + 0.5, stand[1] + EYE_HEIGHT, stand[2] + 0.5)


def visible(eye: tuple[float, float, float], target: tuple[int, int, int],
            open_cells: set[tuple[int, int, int]]) -> bool:
    """Sichtlinie Auge -> Zielzelle, gewertet auf dem Grab-Plan statt auf der Welt.

    F-088: `reach` ist nur eine Entfernung. Die Nische liegt 1 Block hinter der
    Gangwand (x640), der Pfropfen steht im Gangmaul — dann ist keine Rahmenzelle
    zu sehen und `/bucket/empty` (echter Raycast, F-045/F-046) kann nicht gießen.
    Deshalb hier ein Raymarch: jede Zelle vor dem Ziel muss ausgehoben sein.
    """
    tx, ty, tz = target[0] + 0.5, target[1] + 0.5, target[2] + 0.5
    span = max(abs(tx - eye[0]), abs(ty - eye[1]), abs(tz - eye[2]))
    steps = max(2, int(span / 0.02))
    seen: set[tuple[int, int, int]] = set()
    for i in range(1, steps + 1):
        f = i / steps
        cell = (math.floor(eye[0] + (tx - eye[0]) * f),
                math.floor(eye[1] + (ty - eye[1]) * f),
                math.floor(eye[2] + (tz - eye[2]) * f))
        if cell == target:
            return True
        if cell in seen:
            continue
        seen.add(cell)
        if cell not in open_cells:
            return False
    return True


def reach_report(plan: dict, open_cells: set[tuple[int, int, int]]) -> list[dict]:
    """Je Rahmenzelle: sichtbar aus der Standzelle? (Plan-Geometrie, keine Weltmessung)"""
    eye = eye_of(tuple(plan["stand"]))
    out = []
    for step in plan["steps"]:
        frame = tuple(step["frame"])
        out.append({"frame": list(frame), "reach": step["reach"],
                    "visible": visible(eye, frame, open_cells)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Portal-Nische im Fels vermessen (nur lesend).")
    ap.add_argument("--probe", action="store_true", help="Messung wirklich ausfuehren")
    ap.add_argument("--x", nargs=2, type=int, default=[637, 642])
    ap.add_argument("--y", nargs=2, type=int, default=[-55, -49])
    ap.add_argument("--z", nargs=2, type=int, default=[-494, -489])
    ap.add_argument("--plane", type=int, default=DEFAULT["plane"])
    ap.add_argument("--z0", type=int, default=DEFAULT["z0"])
    ap.add_argument("--y0", type=int, default=DEFAULT["y0"])
    ap.add_argument("--plan", action="store_true", help="aus dem gespeicherten Profil den Guss-Plan schreiben")
    ap.add_argument("--reach", action="store_true",
                    help="Sichtlinie Stand -> Rahmenzellen auf dem Grab-Plan pruefen (F-088)")
    a = ap.parse_args()
    if a.reach:
        import portal_access
        sections = portal_access.plan()["sections"]
        dig = {(x, y, z) for sec in sections.values() for x, y, z in sec["cells"]}
        plan = pour_plan("x", a.plane, a.z0, a.y0)
        open_cells = dig | {tuple(c) for c in plan["carve"]}
        open_cells -= {tuple(c) for c in plan["plug"]}
        rep = reach_report(plan, open_cells)
        blocked = [r for r in rep if not r["visible"]]
        print(f"Stand {plan['stand']}, Nische x={plan['plane']}, "
              f"Pfropfen {plan['plug']}")
        for r in rep:
            print(f"  {'sichtbar' if r['visible'] else 'VERDECKT'} {r['frame']} "
                  f"(reach {r['reach']})")
        print(f"{len(rep) - len(blocked)}/{len(rep)} Rahmenzellen aus der Standzelle sichtbar"
              f"{' — Guss so NICHT ausfuehrbar' if blocked else ''}")
        return 1 if blocked else 0
    if a.plan:
        prof = json.load(open(PROFILE))
        cells = prof["cells"]
        res = evaluate(cells, "x", a.plane, a.z0, a.y0)
        if not res["ok"]:
            print("Profil taugt nicht als Standort:")
            for p in res["problems"]:
                print("  ROT:", p)
            return 1
        plan = pour_plan("x", a.plane, a.z0, a.y0)
        out = os.path.join(HERE, "..", "state", "portal-pour-plan-2026-12-12.json")
        with open(out, "w") as f:
            json.dump(plan, f, indent=1)
        print(f"Nische {len(plan['carve'])} Zellen ({plan['plane']}, y{a.y0}..{a.y0 + 4}, "
              f"z{a.z0}..{a.z0 + 3}), Stand {plan['stand']}")
        print(f"Pfropfen (erst nach dem Guss oeffnen): {plan['plug']}")
        print(f"{len(plan['steps'])} Guss-Zellen, groesste Reichweite "
              f"{max(s['reach'] for s in plan['steps'])} → {out}")
        return 0
    if not a.probe:
        print("nur lesende Messung — mit --probe starten")
        return 0
    e = dict(line.split("=", 1) for line in
             open(os.path.expanduser("~/.secrets/aibrain-mc.env")).read().splitlines() if "=" in line)
    s = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]), e["AIBRAIN_MC_RCON_PASSWORD"])
    (x0, x1), (y0, y1), (z0, z1) = a.x, a.y, a.z
    cells: dict[str, str] = {}
    t0 = time.time()
    not_loaded = 0
    try:
        print(s.cmd(f"forceload add {x0} {z0} {x1} {z1}"))
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                for x in range(x0, x1 + 1):
                    cell = "?"
                    for label, blk in (("a", "minecraft:air"), ("L0", "minecraft:lava[level=0]"),
                                       ("L", "minecraft:lava"), ("W", "minecraft:water")):
                        r = s.cmd(f"execute if block {x} {y} {z} {blk}")
                        if "not loaded" in r:
                            not_loaded += 1
                            continue
                        if "Test passed" in r:
                            cell = label
                            break
                    cells[f"{x},{y},{z}"] = "s" if cell == "?" else cell
        print(s.cmd(f"forceload remove {x0} {z0} {x1} {z1}"))
        print(s.cmd("forceload query"))
    finally:
        s.close()
    dt = time.time() - t0
    res = evaluate(cells, "x", a.plane, a.z0, a.y0)
    res.update(window=[x0, x1, y0, y1, z0, z1], seconds=round(dt, 1), not_loaded=not_loaded,
               plane=a.plane)
    with open(PROFILE, "w") as f:
        json.dump({"result": res, "cells": cells}, f, indent=1)
    print(f"{len(cells)} Zellen in {dt:.0f}s, {not_loaded}x 'not loaded' → {PROFILE}")
    print(f"Rahmen {len(res['frame'])} Zellen, Innenraum {len(res['interior'])}:")
    if res["ok"]:
        print("STANDORT OK — Nische 4x5x1 schneiden, dann je Rahmenzelle Lava + Wasser.")
        return 0
    for p in res["problems"]:
        print("  ROT:", p)
    return 1


if __name__ == "__main__":
    sys.exit(main())
