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
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

from mcenv import rcon_settings
from nbt_inventory import parse_inventory
from rcon import run
from serverlock import ServerBusy, server_lock

BOT = "Survivor"
PASS, FAIL = [], []
CHECKS: list[dict] = []
RUNS = Path(__file__).resolve().parent.parent / "state" / "runs.jsonl"
ROOT = Path(__file__).resolve().parent.parent


def run_meta() -> dict:
    """Same identity fields as lab.py: unique id, host, code version (OPS-6)."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT, capture_output=True, text=True, timeout=10, check=False,
        ).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        commit = None
    return {"run_id": uuid.uuid4().hex, "host": socket.gethostname(), "commit": commit}


def cmd(command: str, port: int) -> str:
    host, _, password = rcon_settings()
    try:
        return run(host, port, password, command)
    except Exception as error:  # noqa: BLE001
        return f"RCON error: {error}"


def check(name: str, ok: bool, detail: str = "") -> None:
    (PASS if ok else FAIL).append(name)
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")


def inventory(port: int) -> dict[str, int]:
    return parse_inventory(cmd(f"data get entity {BOT} Inventory", port))


def run_checks() -> int:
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
    # Kill counters are kept by the server, not reported by the agent. They
    # only observe: no item, effect or entity is created.
    for obj, mob in KILL_OBJECTIVES.items():
        cmd(f"scoreboard objectives remove {obj}", port)
        cmd(f"scoreboard objectives add {obj} minecraft.killed:minecraft.{mob}", port)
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
    kills = {mob: kill_count(BOT, obj, port) for obj, mob in KILL_OBJECTIVES.items()}
    for obj in KILL_OBJECTIVES:
        cmd(f"scoreboard objectives remove {obj}", port)
    # A skeleton drops 0-2 bones and 0-2 arrows, so bones alone miss about a
    # third of real kills (run 7: skeleton killed, 1 arrow, 0 bones). Arrows
    # count because the bot starts empty and has no flint or feathers.
    drops = {item: inv.get(f"minecraft:{item}", 0) for item in HOSTILE_DROPS}
    check("hostile mob killed (server kill counter)", sum(kills.values()) > 0,
          " ".join(f"{mob}={n}" for mob, n in kills.items()))
    check("mob drops collected", any(drops.values()),
          " ".join(f"{item}={n}" for item, n in drops.items()))

    print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} passed")
    record_run(final, inv, start_inv)
    return 0 if not FAIL else 1


def record_run(final: str, inv: dict[str, int], start_inv: dict[str, int]) -> None:
    """Append the run to state/runs.jsonl in the lab's record format."""
    record = {
        "id": "survival-full", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "bot": BOT,
        "passed": not FAIL, "checks": CHECKS, "agent": final.strip()[:600],
        "inventory": inv, "inventory_start": start_inv,
    }
    record.update(run_meta())
    RUNS.parent.mkdir(exist_ok=True)
    with RUNS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


KILL_OBJECTIVES = {"aib_k_zombie": "zombie", "aib_k_skel": "skeleton"}
HOSTILE_DROPS = ("rotten_flesh", "bone", "arrow")


def kill_count(holder, objective, port):
    reply = cmd(f"scoreboard players get {holder} {objective}", port)
    match = re.search(r"has (\d+) ", reply)
    return int(match.group(1)) if match else 0


def main() -> int:
    """One process per server: survive uses the same server as lab.py (OPS-6)."""
    try:
        with server_lock("survival"):
            return run_checks()
    except ServerBusy as busy:
        print(f"{busy.message}; refusing to start", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
