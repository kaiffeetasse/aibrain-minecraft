#!/usr/bin/env python3
"""Den 242-Zellen-Grabplan zum Portal-Guss abarbeiten (F-095).

Warum: `portal_access.py --plan` rechnet Schacht + Gang + Nische aus, aber nichts
fuehrt die Zellen aus. Der Trockenlauf `pour_test.py --dry-run` hat gezeigt, dass der
60-Zellen-Aufstellraum nie gegraben wurde (Standzelle = Fels, F-095) — ein Client-Lauf
haette bei Schritt 4 abgebrochen. Dieses Skript macht aus dem Plan eine **wiederauf-
nehmbare** Arbeit: jede Zelle wird gestellt, geminen und per RCON als weg belegt.

    python3 scripts/portal_dig.py --dry-run     # nur RCON: was ist schon weg, was fehlt
    python3 scripts/portal_dig.py --execute     # echter Lauf ueber die Mod-API

Reihenfolge (aus `portal_access.plan()["order"]`): Schacht von oben nach unten, dann
Gang, dann Nische. Je Zelle:
  1. Standzelle aus den schon offenen Zellen waehlen (Abstand <= 4.4, F-047),
  2. `/move` dorthin,
  3. RCON `SelectedItem` pruefen — **vor** jedem `/mine` (LEARNINGS 12.12.: ohne
     passendes Werkzeug in der Server-Hand droppt der Block nichts),
  4. `/mine?x=&y=&z=`,
  5. RCON `#minecraft:replaceable` an der Zelle = weg.

Fortschritt: `state/portal-dig.json` (`done`, `failed`, Zeitstempel) — ein zweiter Lauf
setzt dort fort. Kein `/give`, kein `/setblock`, kein `/fill`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

API = "http://127.0.0.1:18799"
PROGRESS = os.path.join(HERE, "..", "state", "portal-dig.json")
REACH = 4.4          # F-047: weiter als 4.4 Bloecke antwortet der Mod "zu weit weg"
ARRIVE_TIMEOUT = 60.0  # F-134: /move ist asynchron — so lange auf Ankunft warten
MINE_WAIT_S = 12.0   # F-134: /mine meldet sofort ok, der Block faellt 1-2 s spaeter (Holz gräbt langsamer)
EYE = 1.62           # Augenhoehe (wie portal_site.LineOfSight)

Step = tuple[int, int, int]


# ---------------------------------------------------------------- reine Funktionen
def load_order(plan: dict) -> list[Step]:
    """Grabzellen in Bauordnung (Schacht -> Gang -> Nische), Duplikate raus."""
    seen: set[Step] = set()
    order: list[Step] = []
    for cell in plan["order"]:
        c = (int(cell[0]), int(cell[1]), int(cell[2]))
        if c not in seen:
            seen.add(c)
            order.append(c)
    return order


def is_support(cell: Step, plan: dict) -> bool:
    """True, wenn die Zelle eine Auflage des Plans ist (darf NICHT gegraben werden)."""
    return tuple(cell) in {(int(x), int(y), int(z)) for x, y, z in plan.get("supports", [])}


def support_violations(order: list[Step], supports) -> list[Step]:
    """Auflagen, die gleichzeitig im Grabplan stehen — dann graebt der Plan sich den Boden weg.

    Der Plan trennt `supports` schon sauber von den Grabzellen ab (Klasse F-080: zwei
    Plaene, jeder fuer sich gruen). Diese Pruefung misst die Trennung, statt sie
    anzunehmen — und sie ist der Grund, warum die Standzelle `642/-54/-492` **im**
    Grabplan steht (F-095), der Ruecken `x639` aber nicht.
    """
    dig = set(order)
    return [(int(c[0]), int(c[1]), int(c[2])) for c in supports
            if (int(c[0]), int(c[1]), int(c[2])) in dig]


def remaining(order: list[Step], air: set[Step]) -> list[Step]:
    """Plan-Reihenfolge ohne die Zellen, die laut RCON schon Luft sind (Fortsetzung)."""
    return [c for c in order if c not in air]


def dist(a, b) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def stand_for(cell: Step, air: set[Step], reach: float = REACH - 0.8) -> Step | None:
    """Naechste schon offene Zelle, aus der man `cell` erreicht (Auge -> Blockmitte).

    Kandidaten: gleiche Ebene zuerst, dann eine/two Ebenen hoeher (im Schacht steht der
    Bot in der Stufe ueber der Zelle), dann Nachbarn auf gleicher Hoehe. Reine Rechnung —
    ob dort wirklich Boden ist, entscheidet der Aufrufer per `/move` + RCON.

    F-134: Abstand — die Rechnung nimmt an, dass der Bot exakt auf der Blockmitte steht.
    F-138 (live 643/-54/-492): 0,4 Bloecke Reserve reichten nicht, weil `wait_arrive` bis
    0,8 in x/z und 1,1 in y akzeptiert; die echte Distanz war 4,77 statt <= 4,0 und der
    Lauf brach mitten im Schacht ab. Reserve jetzt 0,8 (Drift x/z); die y-Toleranz faengt
    der Nachcheck in `mine_cell` ab, der mit klarer Meldung abbricht statt zu luegen.
    """
    x, y, z = cell
    cands: list[Step] = []
    for dy in (0, 1, 2, -1):
        for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1),
                       (1, 1), (1, -1), (-1, 1), (-1, -1), (2, 0), (-2, 0), (0, 2), (0, -2),
                       # F-136: (2,1)/(1,2) fehlten — im 2 breiten Treppenschacht steht der Bot
                       # diagonal zwei Bloecke weg (647/-53/-493 fuer 649/-54/-492) und galt
                       # als „keine Standzelle", obwohl die Distanz 3,2 < 4,0 ist.
                       (2, 1), (2, -1), (-2, 1), (-2, -1),
                       (1, 2), (-1, 2), (1, -2), (-1, -2)):
            cands.append((x + dx, y + dy, z + dz))
    for c in cands:
        if c == cell or c not in air:
            continue
        # Augenpunkt der Standzelle gegen Blockmitte des Ziels
        eye = (c[0] + 0.5, c[1] + EYE, c[2] + 0.5)
        mid = (x + 0.5, y + 0.5, z + 0.5)
        if dist(eye, mid) <= reach:
            return c
    return None


def read_pos(raw: str) -> tuple[float, float, float] | None:
    """Positionszeile aus RCON `data get entity … Pos` lesen (None = nicht lesbar)."""
    m = re.search(r"\[\s*(-?[\d.]+)d?\s*,\s*(-?[\d.]+)d?\s*,\s*(-?[\d.]+)d?\s*\]", raw or "")
    return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None


def wait_arrive(call, session, stand: Step, timeout: float = 60.0,
                interval: float = 1.0) -> tuple[float, float, float] | str | None:
    """Warten, bis der Bot wirklich an der Standzelle ist (F-134).

    `/move` antwortet sofort mit `ok:true` und laeuft dann als Pfad weiter
    (`/state.path > 0`); ohne Warten gräbt der naechste `/mine` aus 30 Bloecken
    Entfernung — der Mod meldet dort trotzdem `ok:true`, die Zelle bleibt fest.
    Rueckgabe: Position, ``"timeout"`` oder ``None`` (Pos nicht lesbar).
    """
    deadline = time.time() + timeout
    while True:
        pos = read_pos(session.command("data get entity SuperAnii Pos"))
        if pos is None:
            return None
        if (abs(pos[0] - (stand[0] + 0.5)) <= 0.8 and abs(pos[2] - (stand[2] + 0.5)) <= 0.8
                and abs(pos[1] - stand[1]) <= 0.6):
            return pos
        if time.time() >= deadline:
            return "timeout"
        time.sleep(interval)


def mine_cell(call, session, cell: Step, air: set[Step], tool: str,
              stand: Step | None = None, tools: list[str] | None = None) -> dict:
    """Eine Zelle graben. Rueckgabe: {ok, reason, stand, damage}.

    F-133: ``tool`` ist nur noch die **Wunsch**klasse (Craft-Ziel). In der Hand
    zaehlt jede Pickelklasse aus ``tools``/``PICKAXES`` — sonst gräbt der Lauf
    mit zwei frischen Holzpickeln im Inventar trotzdem nicht, weil der
    Steinpickel fehlt. Reihenfolge der Hand-Wahl: beste Klasse zuerst.
    """
    stand = stand or stand_for(cell, air)
    if stand is None:
        return {"ok": False, "reason": "keine offene Standzelle in Reichweite", "damage": None}
    mid = (cell[0] + 0.5, cell[1] + 0.5, cell[2] + 0.5)
    arrival = None
    pos0 = read_pos(session.command("data get entity SuperAnii Pos"))
    if pos0 is not None:
        away0 = dist((pos0[0], pos0[1] + EYE, pos0[2]), mid)
        if away0 <= REACH - 0.4:
            # F-134: schon in Reichweite — nicht fuer 1 Block Umweg in eine Sackgasse laufen
            stand = (math.floor(pos0[0]), math.floor(pos0[1]), math.floor(pos0[2]))
            arrival = pos0
    if arrival is None:
        moved = call("/move", x=stand[0], y=stand[1], z=stand[2])
        if not moved.get("ok"):
            return {"ok": False, "reason": f"/move: {moved.get('detail', moved)}", "damage": None}
        arrival = wait_arrive(call, session, stand, timeout=ARRIVE_TIMEOUT)
        if arrival == "timeout":
            # F-139 (live 644/-54/-492): /move blieb „stuck at (647.30,-52.00,-493.30) no progress",
            # waehrend /goto dieselbe Zelle in 20 s erreichte (dort laeuft der A*-Planer).
            # Also einmal mit /goto nachfassen, statt den Lauf am Schachtboden abzubrechen.
            call("/goto", x=stand[0], y=stand[1], z=stand[2])
            arrival = wait_arrive(call, session, stand, timeout=ARRIVE_TIMEOUT)
        if arrival == "timeout":
            return {"ok": False, "reason": f"/move und /goto kamen nicht an Standzelle {stand} "
                                          f"(je 60 s) — F-139", "damage": None, "stand": stand}
    wanted = [t for t in (tools or PICKAXES) if t in USE_LIMIT or t.replace("minecraft:", "") in USE_LIMIT]
    wanted = [t if t.startswith("minecraft:") else f"minecraft:{t}" for t in wanted]
    if tool not in wanted:
        wanted.append(tool)
    hand = session.command("data get entity SuperAnii SelectedItem")
    dmg = damage_of(hand)
    got = re.search(r'id:\s*"(minecraft:[a-z_]*pickaxe)"', hand)
    if got is None:
        for cand in wanted:
            call("/hotbar", item=cand, slot=0)
            # F-141: der Hand-Wechsel ist asynchron — direkt nach /hotbar war SelectedItem
            # noch leer („Found no elements matching SelectedItem") und der Lauf brach ab,
            # obwohl 2 Holzpickel im Inventar lagen. Deshalb kurz nachfassen.
            for _ in range(5):
                hand = session.command("data get entity SuperAnii SelectedItem")
                if cand.replace("minecraft:", "") in hand:
                    break
                time.sleep(0.4)
            if cand.replace("minecraft:", "") in hand:
                dmg = damage_of(hand)
                break
        else:
            return {"ok": False, "reason": f"Werkzeug nicht in der Server-Hand: {hand[:80]}",
                    "damage": dmg, "stand": stand}
    if isinstance(arrival, tuple):
        eye = (arrival[0], arrival[1] + EYE, arrival[2])
        away = dist(eye, (cell[0] + 0.5, cell[1] + 0.5, cell[2] + 0.5))
        if away > REACH:
            return {"ok": False, "reason": f"Ziel {away:.2f} Bloecke weg (> {REACH}) — "
                                          f"/mine wuerde nur ok:true luegen (F-134)",
                    "damage": dmg, "stand": stand}
    res = call("/mine", x=cell[0], y=cell[1], z=cell[2])
    if not res.get("ok"):
        return {"ok": False, "reason": f"/mine: {res.get('detail', res)}", "damage": dmg,
                "stand": stand}
    gone = False
    deadline = time.time() + MINE_WAIT_S    # F-134: /mine ist asynchron (~1-2 s je Block)
    while not gone:
        gone = is_replaceable(session, cell)
        if gone or time.time() >= deadline:
            break
        time.sleep(0.5)
    if not gone:
        return {"ok": False, "reason": "Zelle ist laut RCON noch fest", "damage": dmg,
                "stand": stand}
    return {"ok": True, "reason": "", "damage": dmg, "stand": stand}


def damage_of(hand: str) -> int | None:
    m = re.search(r"Damage:\s*(\d+)", hand)
    return int(m.group(1)) if m else 0 if "id:" in hand else None


# Nutzungen je Werkzeug (Vanilla): Holz 59, Stein 131, Eisen 250.
USE_LIMIT = {"wooden_pickaxe": 59, "stone_pickaxe": 131, "iron_pickaxe": 250,
             "diamond_pickaxe": 1561}
# F-133: Hiebe werden ueber ALLE Pickelklassen summiert (LEARNINGS 2026-12-13).
# Reihenfolge = Hand-Wahl im Graben (beste zuerst), Budget nimmt alle.
PICKAXES = ("minecraft:diamond_pickaxe", "minecraft:iron_pickaxe",
            "minecraft:stone_pickaxe", "minecraft:wooden_pickaxe")

INVENTORY_NONE = ("No entity was found", "That entity cannot be found", "Unknown or incomplete")


def tool_plan(cells: int, items: list[dict], tool: str = "minecraft:stone_pickaxe",
              tools: list[str] | None = None) -> dict:
    """Reicht das Werkzeug im Inventar fuer ``cells`` Zellen? (F-098, F-133)

    ``items`` ist ``nbt_inventory.parse_items(...)``. Gezaehlt werden **Hiebe**,
    nicht Stuecke: ein Steinpickel mit Schaden 120 hat noch 11. Das verhindert,
    dass ein Lauf mitten im Schacht ohne Hacke dasteht (F-058) — der Abbruch
    ist vorher eine Zahl, keine Ueberraschung.

    F-133: gezaehlt werden **alle** Pickelklassen im Inventar (``tools``,
    Default ``PICKAXES``), nicht nur die zum Craften vorgesehene Klasse —
    zwei frische Holzpickel decken zusammen so viel wie ein Steinpickel und
    sind damit Werkzeug, kein Fehlbestand. ``craft`` bezieht sich weiter auf
    ``tool`` (die Klasse, die ``tool_prep`` herstellt).
    """
    name = tool.replace("minecraft:", "")
    limit = USE_LIMIT.get(name)
    stock = [i for i in items if i.get("id") == tool]
    if limit is None:
        return {"tool": name, "needed": cells, "remaining": None, "enough": True,
                "limit": None, "pieces": len(stock), "craft": 0,
                "note": f"kein Nutzungs-Limit fuer {name} bekannt — Rechnung aus"}
    counted = list(tools or PICKAXES)
    if tool not in counted:
        counted.insert(0, tool)
    breakdown: list[dict] = []
    remaining = 0
    for t in sorted(counted, key=lambda t: USE_LIMIT.get(t.replace("minecraft:", ""), 10 ** 6)):
        lim = USE_LIMIT.get(t.replace("minecraft:", ""))
        if lim is None:
            continue
        pieces = sum(int(i.get("count") or 1) for i in items if i.get("id") == t)
        if not pieces:
            continue
        hits = sum(int(i.get("count") or 1) * max(0, lim - int(i.get("damage") or 0))
                   for i in items if i.get("id") == t)
        remaining += hits
        breakdown.append({"tool": t.replace("minecraft:", ""), "pieces": pieces, "hits": hits})
    gap = max(0, cells - remaining)
    craft = -(-gap // limit) if gap else 0
    return {"tool": name, "needed": cells, "remaining": remaining,
            "enough": remaining >= cells, "limit": limit,
            "pieces": sum(int(i.get("count") or 1) for i in stock),
            "total_pieces": sum(b["pieces"] for b in breakdown),
            "breakdown": breakdown, "craft": craft, "note": ""}


def tool_note(plan: dict) -> str:
    """Einzeiler fuer Logs: „2× wooden_pickaxe (118) + 1× stone_pickaxe (131)\"."""
    parts = [f"{b['pieces']}× {b['tool']} ({b['hits']})" for b in plan.get("breakdown") or []]
    return " + ".join(parts) if parts else "kein Pickel (0)"


def inventory_items(raw: str) -> list[dict] | None:
    """Inventar-NBT → Eintraege, ``None`` wenn der Spieler nicht auf dem Server ist."""
    if not raw or any(mark in raw for mark in INVENTORY_NONE):
        return None
    import nbt_inventory
    return nbt_inventory.parse_items(raw)



def is_replaceable(session, cell: Step) -> bool:
    x, y, z = cell
    return "Test passed" in session.command(
        f"execute if block {x} {y} {z} #minecraft:replaceable")


def classify(session, cell: Step) -> str:
    x, y, z = cell
    for name in ("air", "water", "lava"):
        if "Test passed" in session.command(f"execute if block {x} {y} {z} minecraft:{name}"):
            return name
    return "solid"


def probe_cells(session, cells: list[Step], progress=None) -> dict:
    """Warum-Zustand je Zelle: air / solid / water / lava. Nur lesend."""
    out = {"air": [], "solid": [], "fluids": []}
    for i, c in enumerate(cells, 1):
        kind = classify(session, c)
        if kind == "air":
            out["air"].append(list(c))
            continue
        if kind in ("water", "lava"):
            out["fluids"].append({"cell": list(c), "kind": kind})
        out["solid"].append(list(c))
        if progress and i % 20 == 0:
            progress(f"  … {i}/{len(cells)} Zellen gelesen")
    return out


def load_progress(path: str) -> dict:
    if not os.path.exists(path):
        return {"done": [], "failed": [], "updated": ""}
    try:
        with open(path) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {"done": [], "failed": [], "updated": ""}
    data.setdefault("done", [])
    data.setdefault("failed", [])
    data.setdefault("updated", "")
    return data


def save_progress(path: str, data: dict) -> None:
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, path)


def _rcon_session(host: str | None = None):
    """RCON-Ziel EINMAL ueber `rcon.target` aufloesen (F-120, Klasse F-110/F-115).

    Vorher baute dieser Aufrufer das Ziel aus drei `env()`-Aufrufen; ein
    Dev-Lauf (`--host 127.0.0.1`) bekam damit Port 25575 + Prod-Passwort und
    starb an "RCON authentication failed".
    """
    import rcon

    target_host, target_port, target_password = rcon.target(host or None)

    class _Session:
        command = staticmethod(lambda cmd: rcon.run(target_host, target_port, target_password, cmd))
        close = staticmethod(lambda: None)

    return _Session()


def main() -> int:
    ap = argparse.ArgumentParser(description="Grabplan Portal-Portal abarbeiten (F-095)")
    ap.add_argument("--dry-run", action="store_true", help="nur RCON: Ist-Zustand + Reihenfolge")
    ap.add_argument("--execute", action="store_true", help="echter Lauf ueber die Mod-API")
    ap.add_argument("--tool", default="minecraft:stone_pickaxe")
    ap.add_argument("--budget", type=int, default=420, help="Sekunden fuer --execute (Default 420)")
    ap.add_argument("--max-switch-damage", type=int, default=120,
                    help="ab diesem Schaden stoppen (Ersatz-Werkzeug noetig)")
    ap.add_argument("--host", default="", help="RCON-Host (leer = rcon.target-Default, F-110)")
    ap.add_argument("--port", type=int, default=18799)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    if not (args.dry_run or args.execute):
        ap.error("--dry-run oder --execute")

    import portal_access

    plan = portal_access.plan()
    order = load_order(plan)
    viol = support_violations(order, plan["supports"])

    session = _rcon_session(args.host)
    prog = load_progress(PROGRESS)
    try:
        print(f"Plan: {len(order)} Grabzellen, {plan['support_count']} Auflagen, "
              f"Stand {plan['stand']}")
        if viol:
            print(f"FEHLER: {len(viol)} Zelle(n) graben ihre eigene Auflage weg: {viol[:5]}")
            return 1
        state = probe_cells(session, order)
        air = {(c[0], c[1], c[2]) for c in state["air"]}
        todo = remaining(order, air)
        print(f"RCON: {len(state['air'])} Luft, {len(state['solid'])} fest, "
              f"{len(state['fluids'])} Fluid")
        for f in state["fluids"]:
            print(f"  FEHL Fluid in {f['cell']}: {f['kind']} — dort nicht graben")
        if prog["done"]:
            print(f"Fortschritt: {len(prog['done'])} Zellen in state/portal-dig.json erledigt")
        print(f"Zu graben: {len(todo)} Zellen")
        for c in todo[:5]:
            print(f"  {c} → Stand {stand_for(c, air) or 'NOCH KEINE (erst Stufe darueber)'}")
        items = inventory_items(session.command("data get entity SuperAnii Inventory"))
        budget = None
        if items is None:
            need = tool_plan(len(todo), [], args.tool) if todo else None
            hint = (f" — Plan-Bedarf: {need['needed']} Zellen / {need['limit']} Hiebe = "
                    f"{need['craft'] or 1}× {need['tool']} frisch" if need and need["limit"] else "")
            print("Werkzeug-Rechnung: Inventar nicht lesbar (Spieler nicht auf dem Server, F-048)"
                  + hint)
        elif todo:
            budget = tool_plan(len(todo), items, args.tool)
            if budget["remaining"] is None:
                print(f"Werkzeug: {budget['note']}")
            else:
                state_word = "reicht" if budget["enough"] else "reicht NICHT"
                print(f"Werkzeug: {tool_note(budget)} = {budget['remaining']} Hiebe "
                      f"fuer {budget['needed']} Zellen — {state_word}"
                      + (f", {budget['craft']} Ersatz vorher craften (F-058)" if budget["craft"] else ""))
        if args.json:
            first = []
            for c in todo[:20]:
                st = stand_for(c, air)
                first.append({"cell": list(c), "stand": list(st) if st else None})
            with open(args.json, "w") as fh:
                json.dump({"total": len(order), "air": len(state["air"]),
                           "todo": len(todo), "fluids": state["fluids"],
                           "support_violations": [list(c) for c in viol],
                           "tool_plan": budget,
                           "first": first}, fh, indent=1)
        if args.dry_run:
            print("Dry-Run: " + ("Plan grabbar (kein Fluid, keine Auflage im Plan)"
                                 if not state["fluids"] else "BLOCKER: Fluid im Grabplan"))
            return 0 if not state["fluids"] else 1
        if not todo:
            print("Nichts zu tun: alle Planzellen sind Luft.")
            return 0

        # ---- echter Lauf (Client noetig) ----
        import connector_cli
        st = connector_cli.call(args.port, "/state")
        if not st.get("inGame"):
            print(f"ABBRUCH: Client nicht im Spiel (`/state` = {st.get('detail', st)}) — F-048")
            return 3
        if budget is not None and budget.get("remaining") is not None and not budget["enough"]:
            print(f"ABBRUCH: Werkzeug reicht fuer {budget['remaining']} von {budget['needed']} Zellen — "
                  f"erst {budget['craft']}× {budget['tool']} craften (F-058), sonst steht der Bot "
                  f"mitten im Schacht ohne Hacke.")
            return 5
        started = time.time()
        ok = failed = 0
        stand = None
        for i, cell in enumerate(todo, 1):
            if time.time() - started > args.budget:
                save_progress(PROGRESS, prog)
                print(f"BUDGET: {i - 1}/{len(todo)} Zellen in {args.budget}s geschafft, "
                      f"Fortschritt gespeichert (Exit 4).")
                return 4
            res = mine_cell(lambda path, **p: connector_cli.call(args.port, path, **p),
                            session, cell, air, args.tool, stand)
            if res["ok"]:
                ok += 1
                air.add(cell)
                prog["done"].append(list(cell))
                stand = res.get("stand")
                print(f"{i}. {cell} ok (Stand {stand})")
                if isinstance(res["damage"], int) and res["damage"] >= args.max_switch_damage:
                    save_progress(PROGRESS, prog)
                    print(f"STOPP: Werkzeug bei Schaden {res['damage']} — Ersatz noetig "
                          f"(F-058), Fortschritt gespeichert.")
                    return 4
            else:
                failed += 1
                prog["failed"].append({"cell": list(cell), "reason": res["reason"]})
                print(f"{i}. {cell} FEHL: {res['reason']}")
                save_progress(PROGRESS, prog)
                print("ABBRUCH beim ersten Fehlschlag (kein Weiterraten).")
                return 1
            if i % 10 == 0:
                save_progress(PROGRESS, prog)
        save_progress(PROGRESS, prog)
        print(f"FERTIG: {ok} Zellen gegraben, {failed} Fehler.")
        return 0 if failed == 0 else 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
