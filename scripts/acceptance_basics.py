#!/usr/bin/env python3
"""Grundmechaniken-Abnahme gegen einen echten Client + Testserver (F-184).

Prueft die Dinge, die ein Spieler als selbstverstaendlich erwartet, am echten
Spielzustand (Connector-API + RCON), nicht an Mocks:

  1. Stein abbauen: richtige Spitzhacke in der Hand, Cobblestone-Drop kommt an.
  2. Erz ohne passende Spitzhacke (nur Holz): /mine verweigert statt Hand-Klopfen.
  3. Werkbank setzen, oeffnen, Steinspitzhacke craften (3 Cobble + 2 Staebe).
  4. Erz mit Steinspitzhacke abbauen: Block weg, Roh-Eisen-Drop kommt an.
  5. Ofen setzen, Roh-Eisen mit Kohle schmelzen -> Eisenbarren.
  6. Nicht senkrecht graben: /mine auf den Block unter den Fuessen weicht erst aus.
  7. Memory: remember/forget schreiben und loeschen eigene Welt-Notizen.

Aufruf (Testclient muss laufen, Welt frisch/egal):
    python3 scripts/acceptance_basics.py --api http://127.0.0.1:18850 \
        --rcon-port 25577 --rcon-password aibrain-test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


def api(base: str, path: str, timeout: float = 15.0) -> dict:
    with urllib.request.urlopen(base + path, timeout=timeout) as response:
        return json.loads(response.read())


def block(base: str, pos: tuple[int, int, int]) -> dict:
    x, y, z = pos
    return api(base, f"/block?x={x}&y={y}&z={z}")


def inventory(base: str) -> dict:
    return api(base, "/inventory")


def count(base: str, item: str) -> int:
    items = inventory(base).get("items") or {}
    for key, value in items.items():
        if key.split(":")[-1] == item.split(":")[-1]:
            return int(value)
    return 0


def hand(base: str) -> str:
    inv = inventory(base)
    slot = inv.get("selected", 0)
    stack = (inv.get("slots") or [])[slot] if len(inv.get("slots") or []) > slot else None
    return (stack or {}).get("id", "").split(":")[-1]


def wait_for(base: str, predicate, timeout: float = 15.0, interval: float = 0.25):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = predicate()
        if last:
            return last
        time.sleep(interval)
    return last


class Check:
    def __init__(self) -> None:
        self.failed = 0
        self.passed = 0

    def ok(self, name: str, condition: bool, detail: str = "") -> None:
        mark = "PASS" if condition else "FAIL"
        if condition:
            self.passed += 1
        else:
            self.failed += 1
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""), flush=True)


def rcon_run(port: int, password: str, command: str) -> str:
    from rcon import run as rcon
    return rcon("127.0.0.1", port, password, command)


def feet(base: str) -> tuple[int, int, int]:
    pos = api(base, "/state")["pos"]
    return int(pos[0] // 1), int(pos[1] // 1), int(pos[2] // 1)


def find_spot(base: str) -> tuple[int, int, int] | None:
    bx, by, bz = feet(base)
    for dx, dy, dz in [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, 1, 1), (0, 1, -1)]:
        pos = (bx + dx, by + dy, bz + dz)
        if (pos == (bx, by, bz)) or pos == (bx, by + 1, bz):
            continue
        if block(base, pos).get("id") == "minecraft:air" and not block(base, (pos[0], pos[1] - 1, pos[2])).get("passable", True):
            return pos
    return None


def place_and_verify(base: str, item: str) -> tuple[int, int, int] | None:
    spot = find_spot(base)
    if spot is None:
        return None
    api(base, "/place?x={}&y={}&z={}&item={}".format(*spot, item))
    ok = wait_for(base, lambda: block(base, spot).get("id") == item, timeout=8)
    return spot if ok else None


def mine_until_gone(base: str, pos: tuple[int, int, int], timeout: float = 25.0) -> dict:
    x, y, z = pos
    result = api(base, f"/mine?x={x}&y={y}&z={z}")
    if isinstance(result, dict) and result.get("ok") is False:
        return {"refused": True, "detail": result.get("detail", "")}
    gone = wait_for(base, lambda: block(base, pos).get("id") == "minecraft:air", timeout=timeout, interval=0.4)
    return {"refused": False, "gone": bool(gone), "hand": hand(base)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default=os.environ.get("TEST_CONNECTOR_API", "http://127.0.0.1:18850"))
    parser.add_argument("--rcon-port", type=int, default=25577)
    parser.add_argument("--rcon-password", default="aibrain-test")
    parser.add_argument("--player", default="TestBot")
    args = parser.parse_args()
    base = args.api.rstrip("/")
    check = Check()

    state = api(base, "/state")
    check.ok("Client im Spiel", bool(state.get("inGame")), f"{state.get('name')} @ {state.get('pos')}")

    # Deterministischer Testaufbau in der Testwelt (nur per RCON): Steinplattform
    # hoch in der Luft, Inventar leeren, Startwerkzeug geben. So haengt der Test
    # nicht davon ab, was ein frueherer Lauf im Boden hinterlassen hat.
    rx, ry, rz = 101, 150, -21
    # Erst den Spieler in die Gegend teleportieren (laedt die Chunks), dann bauen.
    rcon_run(args.rcon_port, args.rcon_password, f"tp {args.player} {rx + 0.5} {ry} {rz + 0.5} 0 0")
    time.sleep(2.0)
    setup = [
        f"fill {rx - 4} {ry} {rz - 4} {rx + 4} {ry + 1} {rz + 4} minecraft:air",
        f"fill {rx - 4} {ry - 3} {rz - 4} {rx + 4} {ry - 1} {rz + 4} minecraft:stone",
        f"tp {args.player} {rx + 0.5} {ry} {rz + 0.5} 0 0",
        f"clear {args.player}",
        f"give {args.player} wooden_pickaxe 1",
        f"give {args.player} stone 8",
        f"give {args.player} iron_ore 2",
        f"give {args.player} crafting_table 1",
        f"give {args.player} furnace 1",
        f"give {args.player} cobblestone 5",
        f"give {args.player} stick 2",
        f"give {args.player} raw_iron 2",
        f"give {args.player} coal 2",
    ]
    for command in setup:
        output = rcon_run(args.rcon_port, args.rcon_password, command)
        if "Unknown" in output or "error" in output.lower() or "not loaded" in output.lower():
            print(f"[WARN] RCON {command!r}: {output}", flush=True)
    time.sleep(1.5)
    check.ok("Testaufbau (Plattform + Startkit)", api(base, "/state")["pos"][1] >= ry - 1, str(api(base, "/state")["pos"]))

    # Den echten Agenten-Tool-Pfad (do_mine) testen, nicht nur den rohen Endpunkt.
    os.environ["CONNECTOR_API"] = base
    import connector_agent as agent
    agent.API = base

    # 1. Stein mit Holzspitzhacke: Werkzeug in der Hand, Cobblestone kommt an.
    stone_spot = None
    for dx, dy, dz in [(1, -1, 0), (-1, -1, 0), (0, -1, 1), (0, -1, -1), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)]:
        bx, by, bz = feet(base)
        pos = (bx + dx, by + dy, bz + dz)
        if block(base, pos).get("id") in ("minecraft:stone", "minecraft:deepslate"):
            stone_spot = pos
            break
    if stone_spot is None:
        stone_spot = place_and_verify(base, "minecraft:stone")
    if stone_spot is None:
        check.ok("Stein in Reichweite (Spielvoraussetzung)", False, "kein Stein und kein Platz zum Setzen")
    else:
        before = count(base, "cobblestone")
        res = agent.do_mine(*stone_spot)
        after = count(base, "cobblestone")
        check.ok("Stein bricht mit do_mine", bool(res.get("ok")) and block(base, stone_spot).get("id") == "minecraft:air", str(res)[:160])
        check.ok("Richtige Spitzhacke bei Stein", "pickaxe" in hand(base), f"hand={hand(base)}")
        check.ok("Cobblestone-Drop eingesammelt", after >= before + 1, f"{before} -> {after}")

    # 2. Erz mit Holzspitzhacke: muss verweigert werden (keine Drops).
    ore_spot = place_and_verify(base, "minecraft:iron_ore")
    if ore_spot is None:
        check.ok("Erz setzbar (Spielvoraussetzung)", False, "kein Platz")
    else:
        res = mine_until_gone(base, ore_spot, timeout=4)
        check.ok("Erz mit Holzspitzhacke verweigert", bool(res.get("refused")), str(res))
        check.ok("Erz unversehrt nach Verweigerung", block(base, ore_spot).get("id") == "minecraft:iron_ore")

    # 3. Werkbank -> Steinspitzhacke craften.
    table = place_and_verify(base, "minecraft:crafting_table")
    if table is None:
        check.ok("Werkbank setzbar", False, "kein Platz")
    else:
        check.ok("Werkbank gesetzt", block(base, table).get("id") == "minecraft:crafting_table")
        use = api(base, "/use?x={}&y={}&z={}".format(*table))
        time.sleep(0.6)
        check.ok("Werkbank geoeffnet", bool(api(base, "/state").get("screen") == "CraftingScreen"), f"{use} screen={api(base, '/state').get('screen')}")
        if count(base, "cobblestone") < 3:
            rcon_run(args.rcon_port, args.rcon_password, f"give {args.player} cobblestone {3 - count(base, 'cobblestone') + 1}")
            time.sleep(0.5)
        made_before = count(base, "stone_pickaxe")
        crafted = api(base, "/craft?item=minecraft:stone_pickaxe&count=1", timeout=40)
        check.ok("Steinspitzhacke gecraftet", bool(crafted.get("ok")) and count(base, "stone_pickaxe") > made_before, str(crafted))

    # 4. Erz mit Steinspitzhacke: bricht, Roh-Eisen kommt an (neues Erz setzen).
    if ore_spot is not None and count(base, "stone_pickaxe") > 0:
        iron_before = count(base, "raw_iron")
        res = agent.do_mine(*ore_spot)
        check.ok("Erz mit Steinspitzhacke gebrochen", bool(res.get("ok")) and block(base, ore_spot).get("id") == "minecraft:air", str(res)[:160])
        check.ok("Steinspitzhacke bei Erz in der Hand", hand(base) == "stone_pickaxe", f"hand={hand(base)}")
        got = wait_for(base, lambda: count(base, "raw_iron") >= iron_before + 1, timeout=4)
        check.ok("Roh-Eisen-Drop eingesammelt", bool(got), f"{iron_before} -> {count(base, 'raw_iron')}")

    # 5. Ofen: Roh-Eisen + Kohle -> Eisenbarren.
    furnace = place_and_verify(base, "minecraft:furnace")
    if furnace is None:
        check.ok("Ofen setzbar", False, "kein Platz")
    else:
        ingot_before = count(base, "iron_ingot")
        smelt = api(base, "/smelt?x={}&y={}&z={}&item=minecraft:raw_iron&count=1&fuel=minecraft:coal".format(*furnace))
        ok_smelt = bool(smelt.get("ok"))
        if ok_smelt:
            ok_smelt = bool(wait_for(base, lambda: count(base, "iron_ingot") > ingot_before, timeout=20, interval=0.5))
        status = api(base, "/smelt/status")
        check.ok("Roh-Eisen zu Eisenbarren geschmolzen", ok_smelt, f"{smelt} status={status} ingots={count(base, 'iron_ingot')}")

    # 6. Nicht senkrecht unter die Fuesse graben: ausweichen statt Schacht.
    bx, by, bz = feet(base)
    below = (bx, by - 1, bz)
    if block(base, below).get("id") == "minecraft:air":
        below = place_and_verify(base, "minecraft:stone") or below
        # a freshly placed block may end up elsewhere; the under-foot rule needs the real feet column
        bx, by, bz = feet(base)
        below = (bx, by - 1, bz)
    if block(base, below).get("id") == "minecraft:air":
        check.ok("Block unter den Fuessen vorhanden", False, "kein Boden unter den Fuessen")
    else:
        api(base, "/mine?x={}&y={}&z={}".format(*below))
        moved = wait_for(base, lambda: feet(base)[:1] != (bx,) or feet(base)[2] != bz, timeout=8, interval=0.2)
        detail = api(base, "/state").get("detail", "")
        check.ok("Weicht aus, statt senkrecht zu graben", bool(moved) or "Ausweichen" in detail, f"feet {bx},{by},{bz} -> {feet(base)} detail={detail}")
        api(base, "/stop")

    # 7. Memory: eigene Notizen schreiben und loeschen.
    original_dir, original_file = agent.DATA_DIR, agent.MEMORY_FILE
    try:
        with tempfile.TemporaryDirectory() as tmp:
            agent.DATA_DIR = Path(tmp)
            agent.MEMORY_FILE = Path(tmp) / "agent-memory.md"
            remembered = agent.remember_tool(text="Testbasis: 10,64,-10 (Eingang Nord)")
            check.ok("Memory remember schreibt Welt-Notiz", bool(remembered.get("ok")) and "Testbasis" in agent.memory_text(), str(remembered))
            duplicate = agent.remember_tool(text="Testbasis: 10,64,-10 (Eingang Nord)")
            check.ok("Memory dedupliziert", bool(duplicate.get("ok")) and agent.memory_text().count("Testbasis") == 1)
            forgotten = agent.forget_tool(text="Testbasis")
            check.ok("Memory forget loescht Notiz", bool(forgotten.get("ok")) and "Testbasis" not in agent.memory_text(), str(forgotten))
    finally:
        agent.DATA_DIR, agent.MEMORY_FILE = original_dir, original_file

    print(f"\n{check.passed} bestanden, {check.failed} fehlgeschlagen")
    return 0 if check.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
