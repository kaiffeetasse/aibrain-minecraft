#!/usr/bin/env python3
"""Focused end-to-end test: tame a wolf with bones obtained from skeletons.

Verifies the result independently through entity NBT, not through the agent's
own sentence.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from rcon import run as rcon  # noqa: E402
from serverlock import ServerBusy, server_lock  # noqa: E402

# This script drives the legacy live server on RCON 25575, not the survival
# server (25576). The lock therefore belongs to testserver/ (OPS-6 step 2).
SERVER_DIR = ROOT / "testserver"

BOT = "ConsoleBot"


def cmd(command: str) -> str:
    return rcon("127.0.0.1", 25575, "aibrain-test", command, 20)


def agent_line() -> str:
    return cmd("aibrain agent").strip()


def run_checks() -> int:
    print("== setup ==")
    for command in [
        "difficulty normal",
        "time set midnight",
        f"give {BOT} minecraft:iron_sword 1",
        f"item replace entity {BOT} armor.chest with minecraft:diamond_chestplate",
        f"item replace entity {BOT} armor.head with minecraft:diamond_helmet",
        "kill @e[type=minecraft:wolf]",
        "kill @e[type=minecraft:skeleton]",
        "summon minecraft:wolf 8 -60 8 {NoAI:1b}",
        "summon minecraft:skeleton 4 -60 3 {NoAI:1b}",
        "summon minecraft:skeleton 5 -60 4 {NoAI:1b}",
        "summon minecraft:skeleton 4 -60 5 {NoAI:1b}",
    ]:
        print(f"  {command} -> {cmd(command).strip()[:80]}")

    task = (
        "Stage 1: defeat the three skeletons standing near 4 -60 3 to 5 -60 5 and collect their bones. "
        "Stage 2: tame the wolf standing at 8 -60 8 by feeding it bones until interact_entity "
        "reports tamed=true. Verify the final tamed state and report it."
    )
    print("\n== task ==")
    print(cmd(f"aibrain task {task}").strip())

    deadline = time.time() + 420
    last = ""
    while time.time() < deadline:
        line = agent_line()
        parts = [part.strip() for part in line.split("||")]
        state = parts[0].replace("AGENT", "").strip() if parts else ""
        last = "||".join(parts[2:]).strip() if len(parts) >= 3 else ""
        if state == "idle" and (last.startswith("OK agent:") or last.startswith("FAIL agent:")):
            break
        time.sleep(3)
    print(f"\n== agent result ==\n{last[:400]}")

    print("\n== independent verification ==")
    wolves = cmd("execute as @e[type=minecraft:wolf] run data get entity @s")
    print(wolves[:600])
    # 26.3 represents taming through Owner + Sitting + CollarColor; the old
    # "Tame" byte no longer exists in the entity data.
    tamed = bool(re.search(r"Owner:\s*\[I;", wolves)) and bool(re.search(r"Sitting:\s*1b", wolves))
    owner = bool(re.search(r"Owner:\s*\[I;", wolves))
    skeletons = cmd("execute if entity @e[type=minecraft:skeleton]")
    bones = cmd(f"data get entity {BOT} Inventory")
    bone_count = sum(
        int(match.group(1))
        for match in re.finditer(r'count:\s*(\d+)[^}]*id:\s*"minecraft:bone"', bones)
    ) + sum(
        int(match.group(1))
        for match in re.finditer(r'id:\s*"minecraft:bone"[^}]*count:\s*(\d+)', bones)
    )

    checks = [
        ("wolf is tamed (Owner + Sitting)", tamed),
        ("wolf has an owner uuid", owner),
        ("agent reported success", last.startswith("OK agent:")),
    ]
    print()
    failed = 0
    for name, ok in checks:
        print(("  PASS  " if ok else "  FAIL  ") + name)
        failed += 0 if ok else 1
    print(f"\n{len(checks) - failed}/{len(checks)} checks passed")
    print(f"bones still in inventory: {bone_count}; skeletons present: {'Test passed' in skeletons}")
    return 1 if failed else 0


def main() -> int:
    try:
        with server_lock("tame", SERVER_DIR):
            return run_checks()
    except ServerBusy as busy:
        print(f"{busy.message}; refusing to start", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
