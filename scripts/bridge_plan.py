#!/usr/bin/env python3
"""Brückenplan aus der Bodenmessung — welche nassen Wegzellen wirklich eine Brücke brauchen (F-064/F-071).

Warum: `route_ground.py` meldet „wasser" für jede Zelle, in der es im Fenster
foot…foot+2 Wasser findet — es sagt aber **nicht**, auf welcher y-Ebene das
Wasser steht. Dadurch landete `608/−363` (Wasser auf y64, fester Boden auf y63,
F-069) im Brückenplan, obwohl dort kein Block gesetzt werden darf: eine
Cobblestone auf y62 würde unter dem Boden verschwinden. Umgekehrt braucht eine
Zelle mit Wasser auf y62 und Ranke auf y63 einen anderen Handgriff als eine mit
Luft darüber.

Dieses Skript liest die Boden-Rohdaten (JSON aus `route_ground.py --json`) und
prüft je nasser Zelle **einzeln** y = foot, foot+1, foot+2 über RCON:

  ``bruecke``            Wasser auf der Gehebene (foot) ⇒ Cobblestone auf foot
  ``bruecke_tief``       Wasser auf foot, Wasser auch darüber ⇒ ein Block reicht
  ``wasser_ueber_kopf``  Gehebene trocken/fest, Wasser nur darüber ⇒ KEINE Brücke
  ``unklar``             Wasser auf foot, aber keine Auflage darunter ⇒ von Hand

Je Brückenzelle steht im Plan: y der Wasserzelle (Setz-Ebene), was auf foot+1
steht (Ranke ⇒ vorher weg), ob foot−1 fest ist, und ob die Zelle eine Quelle ist
(Quelle bleibt nach dem Setzen keine Wasserquelle mehr — nur Notiz, kein Mangel).

Exit 0 = alle nassen Zellen erklärt, Plan vollständig.
Exit 1 = Widerspruch (Zelle aus der Bodenmessung ist heute kein Wasser ⇒ neu messen).
Exit 2 = Chunk nicht geladen (kein Beweis möglich).

Usage:
  python3 scripts/bridge_plan.py --ground state/route-ground-base-village-2026-12-12.json --forceload
  python3 scripts/bridge_plan.py --ground … --json state/bridge-plan.json
  python3 scripts/bridge_plan.py --ground … --verify       # nach dem Bauen
"""
from __future__ import annotations

import argparse
import json
import sys

HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
sys.path.insert(0, HERE)
from block_probe import Session, probe  # noqa: E402
from route_mask import env, unloaded_chunks  # noqa: E402

PASSABLE = "#minecraft:replaceable"
MATERIAL = "minecraft:cobblestone"
ABOVE = 2


def wet_cells(ground: dict) -> list[tuple[int, int]]:
    """Verschiedene nasse Zellen in Routenreihenfolge (Doppelzählung raus)."""
    out: list[tuple[int, int]] = []
    for cell in ground.get("cells", []):
        if cell.get("kind") != "wasser":
            continue
        key = (int(cell["x"]), int(cell["z"]))
        if key not in out:
            out.append(key)
    return out


def profile(probe_fn, x: int, z: int, foot: int) -> dict:
    """Wasser/Auflage einer Zelle, y-Ebene für y-Ebene."""
    def ask(y: int, block: str) -> bool:
        hit, err = probe_fn(x, y, z, block)
        if err:
            raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err}")
        return hit

    waters = [y for y in range(foot, foot + ABOVE + 1) if ask(y, "minecraft:water")]
    if not waters:
        return {"x": x, "z": z, "kind": "kein_wasser", "waters": []}
    set_y = waters[0]
    over = ask(set_y + 1, "minecraft:vine") and "vine" or (
        "air" if ask(set_y + 1, "minecraft:air") else "block")
    # Auflage ist eine Notiz, kein Veto: ein Block in einer Wasserzelle hält sich
    # selbst — verweigert wird nur, wo die Gehebene gar keinen Boden hat.
    support = ask(foot - 1, PASSABLE) is False and not ask(foot - 1, "minecraft:water")
    foot_floor = (not ask(foot, PASSABLE)) or ask(foot, "minecraft:water")
    source = ask(set_y, "minecraft:water[level=0]")
    deep = (set_y + 1) in waters
    if set_y == foot:
        kind = "bruecke_tief" if deep else "bruecke"
    elif foot_floor:
        kind = "wasser_ueber_kopf"           # Weg ist auf foot fest, Wasser schwimmt darüber
    else:
        kind = "unklar"                      # kein Boden auf Gehebene, Wasser darüber
    return {"x": x, "z": z, "kind": kind, "set_y": set_y, "waters": waters,
            "over": over, "source": source, "support": support, "deep": deep}


def classify_all(probe_fn, cells, foot: int) -> list[dict]:
    return [profile(probe_fn, x, z, foot) for x, z in cells]


def report(plans: list[dict], material: str = MATERIAL) -> dict:
    bridges = [p for p in plans if p["kind"].startswith("bruecke")]
    vines = [p for p in bridges if p.get("over") == "vine"]
    unclear = [p for p in plans if p["kind"] in ("unklar", "kein_wasser")]
    print(f"{len(plans)} nasse Zelle(n): {len(bridges)} Brücke(n), "
          f"{len(plans) - len(bridges) - len(unclear)} über Kopf, {len(unclear)} unklar")
    for p in bridges:
        note = []
        if p.get("over") == "vine":
            note.append("Ranke auf y%d zuerst abbauen" % (p["set_y"] + 1))
        if p.get("source"):
            note.append("Quelle")
        if p.get("deep"):
            note.append("Wasser auch darüber")
        print(f"  Brücke {p['x']}/{p['set_y']}/{p['z']}  {material}"
              + (" — " + ", ".join(note) if note else ""))
    for p in plans:
        if p["kind"] == "wasser_ueber_kopf":
            print(f"  kein Block: {p['x']}/{p['z']} hat Wasser nur auf "
                  f"{'/'.join('y%d' % y for y in p['waters'])} (Gehebene fest)")
    for p in unclear:
        print(f"  UNKLAR: {p['x']}/{p['z']} {p['kind']} — von Hand prüfen")
    return {"cells": plans, "bridges": len(bridges), "vines": len(vines),
            "unclear": len(unclear), "material": material,
            "steps": [{"x": p["x"], "y": p["set_y"], "z": p["z"],
                       "block": material.split(":")[-1],
                       "vine_first": p.get("over") == "vine"} for p in bridges]}


def verify_steps(probe_fn, steps: list[dict], material: str = MATERIAL) -> int:
    """Abnahme gegen den **Plan**, nicht gegen eine neue Messung.

    Grund (F-077): eine gesetzte Brücke füllt ihre Wasserzelle — eine frische
    Messung derselben Zelle liefert dann ``kein_wasser``, die Zelle verschwindet
    aus der Liste und die Abnahme meldete „0/0 gesetzt" / Exit 0. Deshalb werden
    hier die Setz-Zellen (x/y/z + Block) aus dem Plan-JSON geprüft.
    """
    missing = 0
    for step in steps:
        x, y, z = int(step["x"]), int(step["y"]), int(step["z"])
        hit, err = probe_fn(x, y, z, material)
        if err:
            raise SystemExit(f"RCON-Fehler bei {x}/{y}/{z}: {err}")
        if not hit:
            missing += 1
            print(f"  fehlt: {x}/{y}/{z} "
                  f"(Beweis: execute if block {x} {y} {z} {material})")
    print(f"Brücken-Abnahme: {len(steps) - missing}/{len(steps)} gesetzt")
    return 0 if missing == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ground", required=True, help="JSON aus route_ground.py --json")
    ap.add_argument("--foot", type=int, default=62)
    ap.add_argument("--forceload", action="store_true")
    ap.add_argument("--verify", action="store_true", help="nach dem Bauen prüfen (braucht --plan)")
    ap.add_argument("--plan", help="Plan-JSON aus --json: die Zellen, die --verify prüft")
    ap.add_argument("--json")
    args = ap.parse_args()

    if args.verify and not args.plan:
        print("FEHLER: --verify braucht --plan <plan.json> — ohne Plan würde die Abnahme "
              "die Zellen neu messen, die noch Wasser sind (nach dem Bauen „0/0 gesetzt\").")
        return 2

    with open(args.ground, encoding="utf-8") as fh:
        ground = json.load(fh)
    cells = wet_cells(ground)
    if not cells:
        print("keine nassen Zellen in den Rohdaten — nichts zu planen")
        return 0

    steps: list[dict] = []
    if args.verify:
        with open(args.plan, encoding="utf-8") as fh:
            steps = json.load(fh).get("steps", [])
        if not steps:
            print(f"FEHLER: {args.plan} enthält keine 'steps' — kein Abnahme-Beweis möglich.")
            return 2

    e = env()
    session = Session(e["AIBRAIN_MC_RCON_HOST"], int(e["AIBRAIN_MC_RCON_PORT"]),
                      e["AIBRAIN_MC_RCON_PASSWORD"])
    window = None
    data: dict = {}
    try:
        if args.forceload:
            pad = 8
            window = (min(x for x, _ in cells) - pad, min(z for _, z in cells) - pad,
                      max(x for x, _ in cells) + pad, max(z for _, z in cells) + pad)
            print(session.cmd(f"forceload add {window[0]} {window[1]} "
                              f"{window[2]} {window[3]}").strip())
            gone = unloaded_chunks(session, [x for x, _ in cells], [z for _, z in cells])
            if gone:
                print(f"FEHLER: {len(gone)} Chunk(s) nicht geladen — kein Beweis möglich.")
                return 2
        probe_fn = lambda x, y, z, b: probe(session, x, y, z, b)  # noqa: E731
        plans = classify_all(probe_fn, cells, args.foot)
        if args.verify:
            return verify_steps(probe_fn, steps)
        data = report(plans)
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=1)
            print(f"Rohdaten: {args.json}")
    finally:
        if window:
            session.cmd(f"forceload remove {window[0]} {window[1]} {window[2]} {window[3]}")
            print("forceload nachher: " + session.cmd("forceload query").strip())
        session.close()

    return 1 if data.get("unclear") else 0


if __name__ == "__main__":
    raise SystemExit(main())
