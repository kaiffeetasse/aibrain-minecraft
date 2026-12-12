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

# Default-Kandidat (F-088): Nische 3 Ebenen tief — Guss-Molde x640, Aufstellraum
# x641/x642, Ruecken x639 Fels. Rahmen 4 breit (z-493..-490), 5 hoch (y-54..-50).
DEFAULT = dict(axis="x", plane=640, z0=-493, y0=-54, depth=3)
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


# Guss-Treibstoff (F-090). Die Lavaquellen liegen unter dem Stollenboden: Quelle y-56,
# Deckel y-55 (muss aufgehauen werden), Stand beim Fuellen y-54 daneben.
SRC_Y, LID_Y, FEET_Y = -56, -55, -54
WATER_SOURCE = (672, 62, -493)      # Teich-Quelle, BAUKASTEN 09:31: water[level=0]
WATER_MODES = ("portable", "pond")  # F-091: portable = 1 Fuellung, danach Quelle mitnehmen
# F-092: `portable` rechnet mit einer Mechanik, die im Spiel **nicht** belegt ist (Wasser darf
# nicht in die Lavazelle selbst laufen). Ein ungetesteter Modus darf nicht der Default sein —
# `pond` (14 Wege nach oben) ist die ehrliche Zahl, bis der Guss-Test portable belegt hat.
WATER_MODE_DEFAULT = "pond"
PENDEL_MAX = 4.4                    # Arm-Reichweite je Guss (F-047) — NICHT der Laufweg
# F-090: der Laufweg Deckel->Guss-Stand ist keine Reichweite. `walk_steps` zaehlt Schritte
# im Stollen (y-54), der Vergleich mit 4,4 war eine Einheiten-Verwechslung (LEARNINGS 12.12.).
# Budget aus der Zeit: 4,3 Bloecke/s im Stollen, 14 Zellen x 2 x 16 Schritte = 448 Schritte
# ≈ 105 s Laufweg + ~14 x 10 s Fuellen/Giessen ⇒ < 5 min, passt in einen 20-min-Lauf.
PENDEL_MAX_WALK = 16                # einseitiger Laufweg Deckel <-> Guss-Stand in Schritten
SOURCES_DEFAULT = os.path.join(HERE, "..", "state", "lava-pour-plan-2026-12-12.json")


def load_sources(path: str | None = None) -> list[dict]:
    """Verifizierte Lavaquellen aus `pour_plan.py --need N --verify` (source/lid/stand)."""
    d = json.load(open(path or SOURCES_DEFAULT))
    return [{"source": list(p["source"]), "lid": list(p["lid"]), "stand": list(p["stand"])}
            for p in d.get("pours", [])]


def walk_steps(start, goal, walk_cells: set) -> int | None:
    """Laufweg in Schritten auf y-54 (BFS) — Abstand ist keine Begehbarkeit (F-088-Lehre)."""
    from collections import deque
    start, goal = tuple(start), tuple(goal)
    if start not in walk_cells or goal not in walk_cells:
        return None
    q, dist = deque([start]), {start: 0}
    while q:
        cur = q.popleft()
        if cur == goal:
            return dist[cur]
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1], cur[2] + dz)
            if nxt in dist or nxt not in walk_cells:
                continue
            dist[nxt] = dist[cur] + 1
            q.append(nxt)
    return None


def open_lids_from_profile(cells: dict[str, str], sources: list[dict]) -> list[list[int]]:
    """Deckel gelten nur als offen, wenn das gemessene Profil dort Luft liest (F-090)."""
    out = []
    for s in sources:
        x, y, z = s["lid"]
        if cells.get(f"{x},{y},{z}") == "a":
            out.append(list(s["lid"]))
    return out


def water_plan(mode: str, stand, frames: int, initial=WATER_SOURCE) -> dict:
    """Wasserseite des Gusses als eigene Rechnung (F-091).

    F-091: der Plan schrieb „1 Wasserquelle, wird wiederverwendet" und trug als einzige
    Wasserzelle den Teich 62 Bloecke ueber dem Portal; im gemessenen Tiefenfenster
    (y-59..-53) stand **0 x Wasser**. Also wird die Wasserseite jetzt explizit gerechnet:

    * `pond`     — je Zelle eine Eimer-Fuellung am Teich ⇒ `frames` Wege nach oben.
    * `portable` — **eine** Fuellung am Teich, danach wird die gegossene Quelle je Zyklus
      aufgenommen (`bucket/fill`) und neben der naechsten Lavazelle neu gegossen
      (`bucket/empty`). Das traegt nur, wenn das Wasser **nicht** in die Lavazelle selbst
      laeuft (dann ist es verbraucht, F-045/F-046) — im Spiel ungetestet (F-092).

    Beide Modi nennen ihre Zahl; kein Modus behauptet mehr „verbraucht kein Wasser".
    """
    if mode not in WATER_MODES:
        raise ValueError(f"unbekannter Wasser-Modus {mode!r}, erlaubt: {WATER_MODES}")
    stand = tuple(stand)
    height = abs(stand[1] - initial[1])
    if mode == "pond":
        return {"mode": "pond", "initial_fill": list(initial), "refills": 0,
                "trips_up": frames, "water_cells": 1, "walk_per_cycle": 2 * height, "height": height,
                "note": (f"je Rahmenzelle 1 Eimer-Fuellung am Teich {list(initial)}: "
                         f"{frames} Wege nach oben ({height} Bloecke Hoehe); im Tiefenfenster "
                         f"y-59..-53 gibt es kein Wasser (F-091)")}
    return {"mode": "portable", "initial_fill": list(initial), "refills": 0,
            "trips_up": 1, "water_cells": 1, "walk_per_cycle": 2, "height": height,
            "note": (f"1 Fuellung am Teich {list(initial)} ({height} Bloecke Hoehe), danach je Zyklus "
                     f"Quelle aufnehmen und neu giessen (~{2} Bloecke); traegt nur, wenn das Wasser "
                     f"nicht in die Lavazelle selbst laeuft (F-045/F-046, im Spiel ungetestet: F-092)")}


def cycles_plan(plan: dict, sources: list[dict], walk_cells: set,
                water: tuple[int, int, int] | None = None,
                lid_open=(), water_mode: str = WATER_MODE_DEFAULT) -> dict:
    """Je Rahmenzelle ein Fueil-/Guss-Zyklus: Quelle -> Deckel -> Stand -> Guss -> Wasser.

    Mit 1 `bucket` + 1 `water_bucket` ist jeder Zyklus ein Pendelgang; die Wasserseite
    steht als eigene Rechnung daneben (`water_plan`, F-091) statt als Behauptung
    „wird wiederverwendet". Jede Lavaquelle wird nur einmal verbraucht — reicht der
    Vorrat nicht, bleibt die Zelle als `keine Quelle` stehen statt doppelt zu fuellen.
    """
    water_cell = list(water or WATER_SOURCE)
    wp = water_plan(water_mode, plan["stand"], len(plan["steps"]), tuple(water_cell))
    stand = tuple(plan["stand"])
    opened = {tuple(c) for c in lid_open}
    pool = [s for s in sources if s["source"][1] == SRC_Y and s["lid"][1] == LID_Y]
    # F-093: Reservierung ueber Koordinaten, nicht ueber Objekt-Identitaet. `u is s` trug nur,
    # solange `pool` und `used` aus einem load_sources()-Aufruf stammten; zwei getrennt geladene
    # Listen (Profil + Quellen-Datei) haetten dieselbe Zelle zweimal verbraucht.
    rows, used, used_cells = [], [], set()
    for step in plan["steps"]:
        frame = tuple(step["frame"])
        best = None
        for s in pool:
            if tuple(s["source"]) in used_cells:
                continue
            cover = tuple(s["stand"])
            d = walk_steps(cover, stand, walk_cells)
            key = (d if d is not None else 10 ** 6,
                   abs(cover[0] - frame[0]) + abs(cover[2] - frame[2]))
            if best is None or key < best[0]:
                best = (key, s, d)
        pour = {"stand": list(stand), "cell": list(frame), "reach": step["reach"]}
        if best is None:
            rows.append({"frame": list(frame), "fill_from": None, "stand_at_cover": None,
                         "cover": None, "cover_state": "—", "pour": pour,
                         "water": water_cell, "water_mode": wp["mode"],
                         "water_walk": wp["walk_per_cycle"], "water_trips_up": 1,
                         "pendel": None, "status": "keine Quelle mehr"})
            continue
        (_, _), src, d = best
        used.append(src)
        used_cells.add(tuple(src["source"]))
        if d is None:
            status = "kein Weg"
        elif step["reach"] > PENDEL_MAX:
            status = f"zu weit (Reichweite {step['reach']:.2f} > {PENDEL_MAX})"
        elif d > PENDEL_MAX_WALK:
            status = f"zu weit (Laufweg {d} Schritte > {PENDEL_MAX_WALK})"
        else:
            status = "ok"
        rows.append({"frame": list(frame), "fill_from": list(src["source"]),
                     "stand_at_cover": list(src["stand"]), "cover": list(src["lid"]),
                     "cover_state": "offen (RCON)" if tuple(src["lid"]) in opened else "geschlossen",
                     "pour": pour, "water": water_cell, "water_mode": wp["mode"],
                     "water_walk": wp["walk_per_cycle"], "water_trips_up": 1,
                     "pendel": d, "status": status})
    fills = sum(1 for r in rows if r["fill_from"])
    pendel = [r["pendel"] for r in rows if r["pendel"] is not None]
    summary = {
        "frames": len(rows), "fills": fills, "gushes": fills, "water_sources": wp["water_cells"],
        "water": water_cell, "water_mode": wp["mode"], "water_trips_up": wp["trips_up"],
        "water_walk": wp["walk_per_cycle"], "water_note": wp["note"],
        "sources_used": len(used),
        "sources_available": len({tuple(s["source"]) for s in pool}),
        "duplicate_sources": len(pool) - len({tuple(s["source"]) for s in pool}),
        "missing": len(rows) - fills,
        "pendel_max": max(pendel) if pendel else None,
        "over_budget": [r["frame"] for r in rows if r["status"] != "ok"],
        "pendel_max_allowed": PENDEL_MAX_WALK,
        "reach_max_allowed": PENDEL_MAX,
    }
    return {"cycles": rows, "summary": summary}


def summary_line(summary: dict) -> str:
    """Summenzeile fuer Log/Register (F-090 verlangt sie wortgleich im Plan).

    F-091: die Wasserseite nennt jetzt Modus und Zahl der Wege nach oben — „1 Wasserquelle,
    wird wiederverwendet" ist ersetzt, weil das Wasser im Tiefenfenster nicht existiert.
    """
    water = ("/".join(map(str, summary["water"])))
    return (f"{summary['fills']} Füllungen, {summary['gushes']} Güsse, "
            f"Wasser {summary['water_mode']}: {summary['water_trips_up']} Weg(e) nach oben "
            f"zur Quelle ({water}), "
            f"Quellen benutzt {summary['sources_used']}/{summary['frames']}, "
            f"Pendel max {summary['pendel_max']} Schritte (Grenze {summary['pendel_max_allowed']}), "
            f"nicht im Budget: {len(summary['over_budget'])}, fehlende Quellen: {summary['missing']}")


def pour_plan(axis: str, plane: int, z0: int, y0: int, sealed: bool = True,
              depth: int = 3, sources: list[dict] | None = None,
              walk_cells: set | None = None, water=None, lid_open=(),
              water_mode: str = WATER_MODE_DEFAULT) -> dict:
    """Reihenfolge fuer den Guss: unten -> Seiten -> oben, Standzelle im Aufstellraum.

    F-080 (12.12. 15:35): die alte Standzelle (plane+1, y0, z0+1) ist *das Gangmaul* —
    Lava aus der Zelle davor laeuft dorthin.
    F-088 (12.12. 18:35): `reach` ist nur eine Entfernung. Mit `depth >= 3` wird ein
    offener Aufstellraum mit ausgehoben (Ebenen plane+1 .. plane+depth-1), die Standzelle
    liegt in der vordersten Ebene — erst damit ist jede Rahmenzelle sichtbar
    (Raymarch, `--reach`). `sealed` (Pfropfen) gilt nur noch fuer die alte 1-tiefe
    Geometrie (`depth == 1`).
    """
    frame = frame_cells(axis, plane, z0, y0)
    order = sorted(frame, key=lambda c: (c[1], c[2]))
    if depth == 1:
        stand = (plane + 2 if sealed else plane + 1, y0, z0 + 1)
    else:
        stand = (plane + depth - 1, y0, z0 + 1)
    plug = [(plane + 1, y0, z0 + 1), (plane + 1, y0 + 1, z0 + 1)] if (sealed and depth == 1) else []
    steps = [{"frame": list(c), "stand": list(stand),
              "reach": round(((c[0] + 0.5 - (stand[0] + 0.5)) ** 2
                              + (c[1] + 0.5 - (stand[1] + 1.62)) ** 2
                              + (c[2] + 0.5 - (stand[2] + 0.5)) ** 2) ** 0.5, 2)}
             for c in order]
    carve = [(plane + d, y0 + dy, z0 + dz)
             for d in range(depth) for dy in range(5) for dz in range(4)]
    out = {"plane": plane, "z0": z0, "y0": y0, "depth": depth, "stand": list(stand),
           "sealed": bool(sealed and depth == 1),
           "plug": [list(c) for c in plug], "open_after": [list(c) for c in plug],
           "carve": [list(c) for c in carve], "steps": steps}
    if sources is not None:
        walk = walk_cells if walk_cells is not None else {
            (x, y, z) for x, y, z in carve if y == FEET_Y} | {
            tuple(s["stand"]) for s in sources if s["stand"][1] == FEET_Y} | {stand}
        cyc = cycles_plan(out, sources, walk, water=water, lid_open=lid_open,
                          water_mode=water_mode)
        out["cycles"] = cyc["cycles"]
        out["cycle_summary"] = cyc["summary"]
        out["water_plan"] = water_plan(water_mode, stand, len(steps),
                                       tuple(water or WATER_SOURCE))
        out["summary"] = summary_line(cyc["summary"])
    return out


def evaluate(cells: dict[str, str], axis: str, plane: int, z0: int, y0: int,
             depth: int = 1) -> dict:
    """Reine Auswertung eines Profils (testbar ohne Welt).

    `Front` ist die Wand **hinter dem Aufstellraum** (plane+depth): bei depth=1 ist das
    die alte Nischenfront (plane+1), bei depth=3 die Rueckwand hinter der Standzelle
    (plane+3) — dort darf nichts offen sein, sonst steht der Bot am Abgrund.
    """
    def at(x: int, y: int, z: int) -> str:
        return cells.get(f"{x},{y},{z}", "?")

    frame = frame_cells(axis, plane, z0, y0)
    inside = interior_cells(axis, plane, z0, y0)
    back = [(x - 1, y, z) for x, y, z in frame + inside]
    front = [(x + depth, y, z) for x, y, z in frame + inside]
    floor = [(x, y0 - 1, z) for x in range(plane, plane + depth) for z in range(z0, z0 + 4)]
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


def needed_cells(axis: str, plane: int, z0: int, y0: int, depth: int) -> list[tuple[int, int, int]]:
    """Nur die Zellen, die `evaluate` liest **plus** alle Grabzellen des Aufstellraums.

    Das alte Fenster x637..642 / y-55..-49 / z-494..-489 waren 252 Zellen; bei 4
    Praedikaten je Zelle kostet das Minuten. Gebraucht werden Rahmen, Innenraum,
    Ruecken, Frontwand, Sohle und die Ebenen, die ausgehoehlt werden (F-088: sonst
    wuerde die neue Aufstellraum-Tiefe gar nicht gemessen).
    """
    frame = frame_cells(axis, plane, z0, y0)
    inside = interior_cells(axis, plane, z0, y0)
    back = [(x - 1, y, z) for x, y, z in frame + inside]
    front = [(x + depth, y, z) for x, y, z in frame + inside]
    floor = [(x, y0 - 1, z) for x in range(plane, plane + depth) for z in range(z0, z0 + 4)]
    carve = [(plane + d, y0 + dy, z0 + dz)
             for d in range(depth) for dy in range(5) for dz in range(4)]
    seen: dict[tuple[int, int, int], None] = {}
    for c in frame + inside + back + front + floor + carve:
        seen.setdefault(c, None)
    return list(seen)


def main() -> int:
    ap = argparse.ArgumentParser(description="Portal-Nische im Fels vermessen (nur lesend).")
    ap.add_argument("--probe", action="store_true", help="Messung wirklich ausfuehren")
    ap.add_argument("--x", nargs=2, type=int, default=[637, 644])
    ap.add_argument("--y", nargs=2, type=int, default=[-55, -49])
    ap.add_argument("--z", nargs=2, type=int, default=[-494, -489])
    ap.add_argument("--plane", type=int, default=DEFAULT["plane"])
    ap.add_argument("--z0", type=int, default=DEFAULT["z0"])
    ap.add_argument("--y0", type=int, default=DEFAULT["y0"])
    ap.add_argument("--depth", type=int, default=DEFAULT["depth"],
                    help="Ebenen: 1 = alte Nische, 3 = Molde + Aufstellraum + Stand (F-088)")
    ap.add_argument("--plan", action="store_true", help="aus dem gespeicherten Profil den Guss-Plan schreiben")
    ap.add_argument("--sources", default=SOURCES_DEFAULT,
                    help="verifizierte Lavaquellen (pour_plan.py --verify), Standard state/lava-pour-plan-2026-12-12.json")
    ap.add_argument("--water", nargs=3, type=int, default=list(WATER_SOURCE),
                    help="Wasserquelle fuer den Wasser-Eimer (Teich, wird EINMAL gefuellt)")
    ap.add_argument("--water-mode", choices=WATER_MODES, default=WATER_MODE_DEFAULT,
                    help="portable = 1 Fuellung + Quelle mitnehmen, pond = je Zelle ein Weg nach oben (F-091)")
    ap.add_argument("--reach", action="store_true",
                    help="Sichtlinie Stand -> Rahmenzellen auf dem Grab-Plan pruefen (F-088)")
    a = ap.parse_args()
    if a.reach:
        import portal_access
        sections = portal_access.plan()["sections"]
        dig = {(x, y, z) for sec in sections.values() for x, y, z in sec["cells"]}
        plan = pour_plan("x", a.plane, a.z0, a.y0, depth=a.depth)
        open_cells = dig | {tuple(c) for c in plan["carve"]}
        open_cells -= {tuple(c) for c in plan["plug"]}
        rep = reach_report(plan, open_cells)
        blocked = [r for r in rep if not r["visible"]]
        over = [r for r in rep if r["reach"] > 4.4]
        print(f"Stand {plan['stand']}, Molde x={plan['plane']}, Tiefe {plan['depth']}, "
              f"Pfropfen {plan['plug']}")
        for r in rep:
            print(f"  {'sichtbar' if r['visible'] else 'VERDECKT'} {r['frame']} "
                  f"(reach {r['reach']})")
        print(f"{len(rep) - len(blocked)}/{len(rep)} Rahmenzellen aus der Standzelle sichtbar, "
              f"reichweite max {max(r['reach'] for r in rep)} (Grenze 4.4)")
        if blocked:
            print("Guss so NICHT ausfuehrbar: Sichtlinie fehlt.")
        elif over:
            print(f"Guss so NICHT ausfuehrbar: {len(over)} Zellen ausser Reichweite.")
        return 1 if (blocked or over) else 0
    if a.plan:
        prof = json.load(open(PROFILE))
        cells = prof["cells"]
        res = evaluate(cells, "x", a.plane, a.z0, a.y0, depth=a.depth)
        if not res["ok"]:
            print("Profil taugt nicht als Standort:")
            for p in res["problems"]:
                print("  ROT:", p)
            return 1
        import portal_access
        plan = pour_plan("x", a.plane, a.z0, a.y0, depth=a.depth)
        dig = {(x, y, z) for sec in portal_access.plan()["sections"].values() for x, y, z in sec["cells"]}
        try:
            sources = load_sources(a.sources)
        except (OSError, KeyError, ValueError) as exc:      # Plan ohne Quellen ist kein Plan (F-090)
            print(f"keine Quellenliste ({a.sources}): {exc}")
            return 1
        walk = dig | {(x, y, z) for x, y, z in plan["carve"] if y == FEET_Y} \
            | {tuple(s["stand"]) for s in sources if s["stand"][1] == FEET_Y}
        try:   # der Stollen aus dem Quellenplan ist der Weg zum Deckel
            walk |= {(x, FEET_Y, z) for x, z in json.load(open(a.sources)).get("corridor", [])}
        except (OSError, ValueError):
            pass
        plan = pour_plan("x", a.plane, a.z0, a.y0, depth=a.depth, sources=sources,
                         walk_cells=walk, water=tuple(a.water),
                         lid_open=open_lids_from_profile(cells, sources),
                         water_mode=a.water_mode)
        out = os.path.join(HERE, "..", "state", "portal-pour-plan-2026-12-12.json")
        with open(out, "w") as f:
            json.dump(plan, f, indent=1)
        print(f"Nische {len(plan['carve'])} Zellen ({plan['plane']}, y{a.y0}..{a.y0 + 4}, "
              f"z{a.z0}..{a.z0 + 3}, Tiefe {plan['depth']}), Stand {plan['stand']}")
        print(f"Pfropfen: {plan['plug']} (kein Pfropfen bei Tiefe >= 2, F-088)")
        print(f"{len(plan['steps'])} Guss-Zellen, groesste Reichweite "
              f"{max(s['reach'] for s in plan['steps'])} → {out}")
        print("F-090-Zyklen:")
        for c in plan["cycles"]:
            print(f"  Rahmen {c['frame']} ← Quelle {c['fill_from']} Stand {c['stand_at_cover']} "
                  f"Deckel {c['cover']} ({c['cover_state']}), Pendel {c['pendel']}, {c['status']}")
        print(plan["summary"])
        print(f"Wasser ({plan['water_plan']['mode']}): {plan['water_plan']['note']}")
        return 0 if not plan["cycle_summary"]["over_budget"] and not plan["cycle_summary"]["missing"] else 1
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
    todo = needed_cells("x", a.plane, a.z0, a.y0, a.depth)
    try:
        print(s.cmd(f"forceload add {x0} {z0} {x1} {z1}"))
        for (x, y, z) in todo:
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
    res = evaluate(cells, "x", a.plane, a.z0, a.y0, depth=a.depth)
    res.update(window=[x0, x1, y0, y1, z0, z1], seconds=round(dt, 1), not_loaded=not_loaded,
               plane=a.plane, depth=a.depth, cells_read=len(todo))
    with open(PROFILE, "w") as f:
        json.dump({"result": res, "cells": cells}, f, indent=1)
    print(f"{len(cells)} Zellen in {dt:.0f}s, {not_loaded}x 'not loaded' → {PROFILE}")
    print(f"Rahmen {len(res['frame'])} Zellen, Innenraum {len(res['interior'])}:")
    if res["ok"]:
        print(f"STANDORT OK — Nische 4x5x{a.depth} schneiden (Molde x{a.plane}, Stand {"x%d" % (a.plane+a.depth-1)}), dann je Rahmenzelle Lava + Wasser.")
        return 0
    for p in res["problems"]:
        print("  ROT:", p)
    return 1


if __name__ == "__main__":
    sys.exit(main())
