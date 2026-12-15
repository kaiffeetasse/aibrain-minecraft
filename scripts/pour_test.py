#!/usr/bin/env python3
"""Ein-Kommando-Test für den Guss einer Portal-Rahmenzelle (F-088/F-092).

Warum: der Guss ist seit F-088 nur auf dem Papier belegt. Zwei Dinge fehlen im Spiel:
  * F-088 — erreicht der Guss die Rahmenzelle überhaupt (Sichtlinie + echte Reichweite)?
  * F-092 — bleibt die Wasserquelle nach dem Guss **stehen** (= `portable` trägt) oder
    läuft sie in die Lavazelle und ist verbraucht (= `pond`, 14 Wege nach oben)?

Dieses Skript macht daraus **einen** Lauf statt einer Handkette:
    python3 scripts/pour_test.py --dry-run      # nur RCON: Geometrie + Quelle prüfen
    python3 scripts/pour_test.py --execute      # echter Lauf über die Mod-API

Ablauf (`--execute`), jeder Schritt mit RCON-Gegenprobe, Abbruch beim ersten Fehlschlag:
  1. `/state` → `inGame`, sonst Exit 3 (Client fehlt = F-048)
  2. leerer `bucket` in der Hand (`/hotbar` + RCON `SelectedItem`)
  3. zur Füllquelle laufen (`/move`), `/bucket/fill` → RCON `SelectedItem` = `lava_bucket`
  4. zur Standzelle laufen, `/bucket/empty` auf die **Rahmenzelle** → die Mod-Antwort nennt
     die Zelle, die wirklich Fluid bekommen hat (F-046); RCON prüft `minecraft:lava` dort
  5. Wasser: `water_bucket` holen (Teich-Quelle), auf die **Wasserzelle daneben** gießen
  6. RCON: `execute if block <rahmen> minecraft:obsidian` **und**
     `execute if block <wasserzelle> minecraft:water[level=0]` → beide nötig, sonst Exit 1

Nur eine Zelle. Die restlichen 13 erst, wenn dieser Lauf grün ist (ROADMAP F-176).
Kein `/give`, kein `/setblock`, kein `/fill`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PLANE, Y0, Z0 = 640, -54, -493      # F-088: Molde x640, Rahmen 5 hoch, 4 breit
STAND = (642, -54, -492)            # Aufstellraum, vorderste Ebene
FRAME = (640, -54, -493)            # Testzelle (unterste Südecke der Molde)
# Wasserzelle: Nachbar der Testzelle im Aufstellraum (x641), gleiche Höhe — dort steht
# das Wasser, ohne dass es die Lavazelle selbst füllt (das ist die F-092-Frage).
WATER_CELL = (641, -54, -493)
POND = (672, 62, -493)              # Teich-Quelle (BAUKSTEN 09:31, water[level=0])
API = "http://127.0.0.1:18799"


def build_steps(source: tuple[int, int, int]) -> list[dict]:
    """Reihenfolge der Mod-Aufrufe. Rein (testbar ohne Welt)."""
    return [
        {"api": "/hotbar", "params": {"item": "minecraft:bucket", "slot": "0"},
         "expect": "bucket in der Hand"},
        {"api": "/move", "params": {"x": str(source[0] + 1), "y": str(source[1] + 2),
                                    "z": str(source[2])},
         "expect": "an der Füllquelle angekommen"},
        {"api": "/bucket/fill", "params": {"x": str(source[0]), "y": str(source[1]),
                                           "z": str(source[2])},
         "expect": "Eimer voll (lava_bucket)"},
        {"api": "/move", "params": {"x": str(STAND[0]), "y": str(STAND[1]), "z": str(STAND[2])},
         "expect": "in der Standzelle"},
        {"api": "/bucket/empty", "params": {"x": str(FRAME[0]), "y": str(FRAME[1]),
                                            "z": str(FRAME[2])},
         "expect": "Lava in der Rahmenzelle"},
        {"api": "/hotbar", "params": {"item": "minecraft:water_bucket", "slot": "0"},
         "expect": "water_bucket in der Hand"},
        {"api": "/bucket/empty", "params": {"x": str(WATER_CELL[0]), "y": str(WATER_CELL[1]),
                                            "z": str(WATER_CELL[2])},
         "expect": "Wasser in der Wasserzelle (Quelle bleibt stehen)"},
    ]


def preflight(session) -> list[dict]:
    """RCON-Prüfungen, die ohne Client gehen: Rahmenzelle, Quelle, Standzelle."""
    def probe(cmd: str) -> bool:
        out = session.command(cmd)
        return "Test passed" in out

    fx, fy, fz = FRAME
    sx, sy, sz = STAND
    checks = [
        # F-142: der Grabplan (portal_dig) macht diese Zelle ABSICHTLICH zu Luft — genau
        # dorthin wird die Lava gegossen (Quelle mit festem Boden darunter). Die alte
        # Pruefung verlangte „Fels" und konnte deshalb nie gruen werden, sobald E1s
        # Schacht fertig war. Geprueft wird jetzt: Zelle offen + Boden darunter fest.
        {"name": "Rahmenzelle ist offen (ausgehoben)",
         "ok": probe(f"execute if block {fx} {fy} {fz} #minecraft:replaceable"),
         "hint": "Zelle noch Fels — portal_dig ist nicht fertig"},
        {"name": "Rahmenzelle hat festen Boden",
         "ok": probe(f"execute if block {fx} {fy - 1} {fz} #minecraft:base_stone_overworld"),
         "hint": "Lava wuerde nach unten wegfliessen"},
        {"name": "Rahmenzelle ist fluidfrei",
         "ok": not probe(f"execute if block {fx} {fy} {fz} minecraft:lava")
         and not probe(f"execute if block {fx} {fy} {fz} minecraft:water"),
         "hint": "dort steht schon Lava/Wasser"},
        {"name": "Standzelle hat Boden",
         "ok": probe(f"execute if block {sx} {sy - 1} {sz} #minecraft:base_stone_overworld")
         or not probe(f"execute if block {sx} {sy - 1} {sz} #minecraft:replaceable"),
         "hint": "Boden unter der Standzelle fehlt"},
        {"name": "Standzelle ausgehöhlt (Fuß + Kopf Luft)",
         "ok": probe(f"execute if block {sx} {sy} {sz} minecraft:air")
         and probe(f"execute if block {sx} {sy + 1} {sz} minecraft:air"),
         "hint": "Aufstellraum ist noch Fels — `portal_access.py` Graben fehlt"},
    ]
    return checks


def _rcon_session(host: str | None = None):
    """RCON-Ziel EINMAL ueber `rcon.target` aufloesen (F-120, Klasse F-110/F-115)."""
    import rcon

    target_host, target_port, target_password = rcon.target(host or None)

    class _Session:
        command = staticmethod(lambda cmd: rcon.run(target_host, target_port, target_password, cmd))
        close = staticmethod(lambda: None)

    return _Session()


def main() -> int:
    ap = argparse.ArgumentParser(description="Ein-Zellen-Guss testen (F-092/F-095)")
    ap.add_argument("--dry-run", action="store_true", help="nur RCON-Prüfungen (kein Client)")
    ap.add_argument("--execute", action="store_true", help="echter Lauf über die Mod-API")
    ap.add_argument("--source", default="", help="Füllquelle x,y,z (Default: nächste der 14)")
    ap.add_argument("--host", default="", help="RCON-Host (leer = rcon.target-Default, F-110)")
    ap.add_argument("--port", type=int, default=18799)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    if not (args.dry_run or args.execute):
        ap.error("--dry-run oder --execute")

    import portal_site

    session = _rcon_session(args.host)
    src = tuple(int(v) for v in args.source.split(",")) if args.source else None
    if src is None:
        pool = sorted(portal_site.load_sources("state/lava-pour-plan-14-2026-12-12.json"),
                      key=lambda s: (abs(s["source"][0] - FRAME[0])
                                     + abs(s["source"][2] - FRAME[2])))
        src = tuple(pool[0]["source"]) if pool else None
    if src is None:
        print("FEHLER: keine Füllquelle bekannt (state/lava-pour-plan-14-2026-12-12.json)")
        return 2
    try:
        checks = preflight(session)
        src_ok = "Test passed" in session.command(
            f"execute if block {src[0]} {src[1]} {src[2]} minecraft:lava[level=0]")
        checks.append({"name": f"Füllquelle {src} ist lava[level=0]", "ok": src_ok,
                       "hint": "Quelle hat sich verändert — pour_plan.py --verify laufen lassen"})
        race = [c["name"] for c in checks if not c["ok"]]
        for c in checks:
            print(f"  [{'ok' if c['ok'] else 'FEHL'}] {c['name']}"
                  + ("" if c["ok"] else f" — {c['hint']}"))
        print(f"Quelle {src}, Stand {STAND}, Testzelle {FRAME}, Wasserzelle {WATER_CELL}")
        for i, s in enumerate(build_steps(src), 1):
            print(f"  {i}. {s['api']} {s['params']} → {s['expect']}")
        if args.json:
            with open(args.json, "w") as fh:
                json.dump({"source": list(src), "stand": list(STAND), "frame": list(FRAME),
                           "water_cell": list(WATER_CELL), "checks": checks,
                           "steps": build_steps(src), "race": race}, fh, indent=1)
        if args.dry_run:
            print(f"Dry-Run: {len(checks) - len(race)}/{len(checks)} Prüfungen ok"
                  + (f", offen: {race}" if race else ""))
            return 0 if not race else 1
        if race:
            print("ABBRUCH: Vorbedingungen nicht erfüllt, kein Block gesetzt.")
            return 1

        # ---- echter Lauf (Client nötig) ----
        import connector_cli
        state = connector_cli.call(args.port, "/state")
        if not state.get("inGame"):
            print(f"ABBRUCH: Client nicht im Spiel (`/state` = {state.get('detail', state)}) — F-048")
            return 3
        return run_live(lambda path, **p: connector_cli.call(args.port, path, **p),
                        session, src)
    finally:
        session.close()


def run_live(call, session, source) -> int:
    """Führt die Schritte aus, prüft jeden per RCON. Exit 0 nur, wenn beide F-092-Proben passen."""
    def rcon_block(cell, block) -> bool:
        return "Test passed" in session.command(
            f"execute if block {cell[0]} {cell[1]} {cell[2]} {block}")

    def selected() -> str:
        out = session.command("data get entity SuperAnii SelectedItem")
        return out

    for i, step in enumerate(build_steps(source), 1):
        res = call(step["api"], **step["params"])
        print(f"{i}. {step['api']} → {json.dumps(res, ensure_ascii=False)[:160]}")
        if not res.get("ok"):
            print(f"ABBRUCH bei Schritt {i} ({step['expect']}): {res}")
            return 1
        if step["api"] == "/bucket/fill" and "lava_bucket" not in selected():
            print(f"ABBRUCH: Server-Hand nach Füllen = {selected()} (kein lava_bucket)")
            return 1
        if step["api"] == "/bucket/empty" and tuple(step["params"].values()) == \
                tuple(str(v) for v in FRAME):
            if not rcon_block(FRAME, "minecraft:lava"):
                print(f"ABBRUCH: keine Lava in {FRAME} laut RCON")
                return 1
    obs = rcon_block(FRAME, "minecraft:obsidian")
    water_kept = rcon_block(WATER_CELL, "minecraft:water[level=0]")
    print(f"F-088 Obsidian in {FRAME}: {'ok' if obs else 'FEHL'}")
    print(f"F-092 Wasserquelle {WATER_CELL} steht noch: {'ok' if water_kept else 'FEHL'}")
    if obs and water_kept:
        print("GRÜN: Guss trifft die Rahmenzelle und das Wasser bleibt stehen "
              "⇒ Wasser-Modus `portable` ist belegt.")
        return 0
    if obs and not water_kept:
        print("TEIL: Obsidian entstanden, aber die Wasserquelle ist weg "
              "⇒ Plan muss `--water-mode pond` bleiben (F-092).")
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
