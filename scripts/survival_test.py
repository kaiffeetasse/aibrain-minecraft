#!/usr/bin/env python3
"""Survival acceptance test: no /give, no /summon, no arena, no creative.

The bot spawns into a fresh normal world with an empty inventory and must
bootstrap itself: chop a tree, craft a table, sticks and a sword, then fight.

Every assertion is read back over RCON (inventory NBT + world state), never
from the agent's own summary.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time

from mcenv import rcon_settings
from rcon import run

BOT = "Survivor"
PASS, FAIL = [], []


def cmd(command: str, port: int) -> str:
    host, _, password = rcon_settings()
    try:
        return run(host, port, password, command)
    except Exception as error:  # noqa: BLE001
        return f"RCON error: {error}"


def check(name: str, ok: bool, detail: str = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")


def inventory(port: int) -> dict[str, int]:
    raw = cmd(f"data get entity {BOT} Inventory", port)
    items: dict[str, int] = {}
    # Entries look like {count: 2, Slot: 0b, id: "minecraft:dirt"} in any order,
    # with optional component compounds that must not confuse the parser.
    for entry in re.findall(r"\{[^{}]*\}", raw):
        match = re.search(r'id: "([^"]+)"', entry)
        if not match:
            continue
        count = re.search(r"count: (\d+)", entry)
        items[match.group(1)] = items.get(match.group(1), 0) + (int(count.group(1)) if count else 1)
    return items


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=rcon_settings()[1])
    # Player data (inventory) persists across restarts, so a reused name would
    # start with the previous run's items. Default: a fresh name per run.
    parser.add_argument("--bot", default="Surv" + time.strftime("%d%H%M"))
    args = parser.parse_args()
    global BOT
    BOT = args.bot
    port = args.port

    print("== setup (no cheats: only spawn the virtual player) ==")
    print(" ", cmd(f"aibrain spawn {BOT}", port).strip())
    start_inv = inventory(port)
    print("  start inventory:", start_inv or "empty")
    if start_inv:
        print("ABORT: bot does not start empty - use a fresh --bot name", file=sys.stderr)
        return 2
    time.sleep(3)
    status = cmd("aibrain status", port)
    print(" ", status.strip())

    print("\n== task ==")
    task = (
        "You start with nothing and no cheats. Play legitimately: "
        "1) find a tree, chop at least 6 logs by hand; "
        "2) craft planks, a crafting table, place it, craft 8 sticks and a wooden sword; "
        "3) hunt 2 hostile mobs (zombie or skeleton) and collect their drops. "
        "Use guide_search if you are unsure about recipes. Report exact inventory counts."
    )
    print(" ", cmd(f'aibrain task {task}', port).strip())

    deadline = time.time() + 900
    idle_seen = 0
    while time.time() < deadline:
        time.sleep(15)
        agent = cmd("aibrain agent", port)
        if "no API key" in agent:
            print(f"  aborting: agent has no API key ({agent.strip()[:120]})")
            return 2
        if "AGENT idle" in agent:
            idle_seen += 1
            if idle_seen >= 2:
                break
        else:
            idle_seen = 0
        match = re.search(r"acting: ([^|]+)", agent)
        print(f"  … {match.group(1).strip() if match else agent.strip()[:90]}")

    final = cmd("aibrain status", port)
    print("\n== final ==")
    print(" ", final.strip()[:600])

    inv = inventory(port)
    print("  inventory:", inv)

    print("\n== independent checks ==")
    check("virtual player exists", "Kein AIBrain" not in final)
    check("survival mode", "Mode survival" in final, "")
    check("sword crafted", any("sword" in key for key in inv), str([k for k in inv if "sword" in k]))
    check("sticks crafted", inv.get("minecraft:stick", 0) >= 2, f"sticks={inv.get('minecraft:stick', 0)}")
    check("wood collected", any(key.endswith(("_log", "_planks")) for key in inv),
          str([k for k in inv if k.endswith(("_log", "_planks"))]))
    check("mob killed (drops present)",
          inv.get("minecraft:rotten_flesh", 0) > 0 or inv.get("minecraft:bone", 0) > 0,
          f"flesh={inv.get('minecraft:rotten_flesh', 0)} bones={inv.get('minecraft:bone', 0)}")

    print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
