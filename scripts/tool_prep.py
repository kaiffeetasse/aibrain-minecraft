#!/usr/bin/env python3
"""Fehlendes Grab-Werkzeug selbst craften — die Luecke hinter F-098 (F-099).

`portal_dig.py --execute` bricht bei zu wenig Werkzeug **vor** dem ersten Hieb
mit Exit 5 ab und sagt „erst N× stone_pickaxe craften" — nur hat das niemand
getan: der Fix nennt eine Zahl, aber kein Kommando besorgt sie. Ein Nachtlauf
haette morgens genau an dieser Zeile gestanden.

Dieses Skript rechnet dieselbe Hiebe-Zahl (`portal_dig.tool_plan`), prueft das
Material des Rezepts und craftet die fehlenden Stuecke am Tisch:

    python3 scripts/tool_prep.py --dry-run --cells 239
    python3 scripts/tool_prep.py --execute --cells 239

Exit-Codes: 0 genug/craftbar-gecraftet · 1 Rezept unbekannt · 3 Client fehlt
(F-048) · 5 Material reicht nicht (mit Zahl) · 6 Craft lief, Inventar zaehlt
trotzdem nicht hoch (Desync, F-015-Klasse).

Kein `/give`, kein `/setblock`: gecraftet wird ueber `/craft` am Tisch, belegt
per RCON-Inventar.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Rezept je Werkzeug (Mod-Rezepttabelle: Spitzhacke = 3 Material oben, 2 Sticks).
RECIPES = {
    "minecraft:stone_pickaxe": {"cobblestone": 3, "stick": 2},
    "minecraft:wooden_pickaxe": {"planks": 3, "stick": 2},
    "minecraft:iron_pickaxe": {"iron_ingot": 3, "stick": 2},
}
INVENTORY_NONE = ("No entity was found", "That entity cannot be found",
                  "Unknown or incomplete")


# ---------------------------------------------------------------- reine Rechnung
def mat_counts(items: list[dict]) -> dict[str, int]:
    """Material-Zaehlung aus `nbt_inventory.parse_items` — ``planks`` summiert alle Holzarten."""
    counts: dict[str, int] = {"planks": 0}
    for it in items:
        item_id = str(it.get("id", ""))
        name = item_id.replace("minecraft:", "")
        counts[name] = counts.get(name, 0) + int(it.get("count") or 1)
        if name.endswith("_planks"):
            counts["planks"] += int(it.get("count") or 1)
    return counts


def prep_plan(cells: int, items: list[dict], tool: str = "minecraft:stone_pickaxe") -> dict:
    """Wie viele Stueck `tool` fehlen fuer `cells` Zellen — und ist das Material da?

    Die Hiebe-Rechnung kommt aus `portal_dig.tool_plan` (131 Nutzungen je
    Steinpickel, Schaden je Stueck abgezogen), damit es **eine** Wahrheit gibt
    und nicht zwei Zahlen fuer denselben Schacht.
    """
    import portal_dig

    need = portal_dig.tool_plan(cells, items, tool)
    craft = int(need.get("craft") or 0)
    recipe = RECIPES.get(tool)
    out = {"tool": need["tool"], "cells": cells, "hits_remaining": need["remaining"],
           "limit": need["limit"], "craft": craft, "ok": True, "missing": {},
           "breakdown": need.get("breakdown", []),
           "total_pieces": need.get("total_pieces", 0),
           "recipe": recipe or {}, "note": need.get("note", "")}
    if craft == 0 or recipe is None:
        return out
    have = mat_counts(items)
    missing = {}
    for material, per_piece in recipe.items():
        required = per_piece * craft
        available = have.get(material, 0)
        if available < required:
            missing[material] = {"need": required, "have": available,
                                 "short": required - available}
    out["missing"] = missing
    out["ok"] = not missing
    return out


def remaining_cells(dig_progress: dict, order: list) -> int:
    """Obergrenze der noch zu grabenden Zellen: Planlänge minus Fortschritt.

    Zellen, die laut RCON schon Luft sind, zaehlen hier mit (kein RCON in dieser
    Rechnung) — lieber ein Stueck Werkzeug zu viel als mitten im Schacht ohne.
    """
    done = {tuple(c) for c in dig_progress.get("done", [])}
    return max(0, len([c for c in order if tuple(c) not in done]))


# ---------------------------------------------------------------- echter Lauf
def _rcon_session(host: str | None = None):
    """RCON-Ziel ueber `rcon.target` aufloesen — nie drei `env()`-Aufrufe (F-110-Klasse).

    Mit `env()` direkt bekam ein Dev-Lauf (`AIBRAIN_RCON_HOST=127.0.0.1`) das
    Prod-Passwort aus `~/.secrets` und starb an „RCON authentication failed" —
    derselbe Fehler, den F-110 fuer `block_probe`/`bauabnahme`/`task_review`
    behoben hat; `tool_prep` war dabei uebersehen worden.
    """
    import rcon

    target_host, target_port, target_password = rcon.target(host or None)

    class _Session:
        command = staticmethod(lambda cmd: rcon.run(target_host, target_port, target_password, cmd))
        close = staticmethod(lambda: None)

    return _Session()


def read_items(session) -> list[dict] | None:
    """Inventar per RCON; ``None``, wenn der Spieler nicht auf dem Server ist."""
    raw = session.command("data get entity SuperAnii Inventory")
    if not raw or any(mark in raw for mark in INVENTORY_NONE):
        return None
    import nbt_inventory
    return nbt_inventory.parse_items(raw)


def count_tool(items: list[dict], tool: str) -> int:
    return sum(int(i.get("count") or 1) for i in items if i.get("id") == tool)


def main() -> int:
    ap = argparse.ArgumentParser(description="Fehlendes Werkzeug craften (F-099)")
    ap.add_argument("--dry-run", action="store_true", help="nur rechnen (RCON-Inventar lesen)")
    ap.add_argument("--execute", action="store_true", help="am Tisch craften (Client noetig)")
    ap.add_argument("--cells", type=int, default=-1,
                    help="noch zu grabende Zellen (Default: aus portal-access-Plan + Fortschritt)")
    ap.add_argument("--tool", default="minecraft:stone_pickaxe")
    ap.add_argument("--port", type=int, default=18799)
    ap.add_argument("--host", default="", help="RCON-Host (leer = rcon.target-Default, F-110)")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    if not (args.dry_run or args.execute):
        ap.error("--dry-run oder --execute")

    cells = args.cells
    if cells < 0:
        import portal_access
        import portal_dig

        order = portal_dig.load_order(portal_access.plan())
        cells = remaining_cells(portal_dig.load_progress(portal_dig.PROGRESS), order)
        print(f"Zellen aus Plan + Fortschritt: {cells} (Obergrenze, Luft zaehlt mit)")

    session = _rcon_session(args.host)
    items = read_items(session)
    if items is None:
        plan = prep_plan(cells, [], args.tool)
        print(f"Inventar nicht lesbar (Spieler nicht auf dem Server, F-048) — "
              f"Plan-Bedarf: {cells} Zellen, {plan['craft']}× {plan['tool']} craften")
        if args.json:
            with open(args.json, "w") as fh:
                json.dump({"cells": cells, "inventory": None, "plan": plan}, fh, indent=1)
        return 3

    plan = prep_plan(cells, items, args.tool)
    hits = plan["hits_remaining"]
    if plan["breakdown"]:
        note = " + ".join(f"{b['pieces']}× {b['tool']} ({b['hits']})"
                          for b in plan["breakdown"])
    else:
        note = "kein Pickel (0)"
    print(f"Werkzeug: {note} = {hits} Hiebe fuer {cells} Zellen")
    if plan["craft"] == 0:
        print("Genug Werkzeug — nichts zu craften.")
    elif plan["recipe"] is None:
        print(f"Rezept fuer {args.tool} unbekannt — craftet nichts (Exit 1).")
    elif not plan["ok"]:
        short = ", ".join(f"{m}: {v['have']}/{v['need']} ({v['short']} fehlen)"
                          for m, v in plan["missing"].items())
        print(f"Material reicht nicht fuer {plan['craft']}× {args.tool}: {short} (Exit 5)")
    else:
        mats = ", ".join(f"{m} {per * plan['craft']}" for m, per in plan["recipe"].items())
        print(f"Craftbar: {plan['craft']}× {args.tool} (Material: {mats})")
    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"cells": cells, "plan": plan}, fh, indent=1)

    if args.dry_run:
        if plan["recipe"] is None:
            return 1
        return 0 if plan["ok"] else 5
    if plan["recipe"] is None:
        return 1
    if not plan["ok"]:
        return 5
    if plan["craft"] == 0:
        return 0

    # ---- craften (Mod-API) ----
    import connector_cli
    import toolchain

    # F-116: toolchain haengt an seinem Modul-Default 18799 — ohne diese Zeile
    # liefe ensure_table()/craft() trotz --port 18800 gegen den falschen Client.
    toolchain.set_port(args.port)

    st = connector_cli.call(args.port, "/state")
    if not st.get("inGame"):
        print(f"ABBRUCH: Client nicht im Spiel (`/state` = {st.get('detail', st)}) — F-048")
        return 3

    before = count_tool(items, args.tool)
    table = toolchain.ensure_table()
    if table is None:
        print("ABBRUCH: kein Tisch erreichbar/aufstellbar.")
        return 3
    made = 0
    for piece in range(1, plan["craft"] + 1):
        # F-117: /craft schliesst das Menue nach jedem Stueck — vor dem naechsten wieder oeffnen.
        toolchain.open_table(table)
        ok = toolchain.craft(args.tool, 1)
        items = read_items(session) or []
        now = count_tool(items, args.tool)
        print(f"  {piece}/{plan['craft']}: {args.tool} {before} → {now} "
              f"({'ok' if ok and now > before else 'FEHL'})")
        if now <= before:
            # F-121: nicht jede Null ist ein Desync — wenn der Craft schon mit
            # `crafting_table_noetig`/`fehlt: …` abgelehnt wurde, ist das die Ursache.
            detail = (toolchain.call("/craft/status") or {}).get("detail", "?")
            print(f"ABBRUCH: kein Stueck entstanden (craft-status: {detail}) — bei "
                  "'crafting_table_noetig' ist der Tisch nicht offen (F-121), sonst Desync (F-015).")
            return 6
        before = now
        made += 1
    after = prep_plan(cells, items, args.tool)
    print(f"FERTIG: {made}× {args.tool} gecraftet, {count_tool(items, args.tool)} Stueck "
          f"= {after['hits_remaining']} Hiebe fuer {cells} Zellen "
          f"({'reicht' if after['craft'] == 0 else 'reicht NICHT'}).")
    return 0 if after["craft"] == 0 else 5


if __name__ == "__main__":
    raise SystemExit(main())
