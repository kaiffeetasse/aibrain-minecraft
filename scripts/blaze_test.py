#!/usr/bin/env python3
"""Final test: obtain blaze rods.

Stage A - walk into a nether portal and actually change dimension.
Stage B - fight blazes in the nether and collect blaze rods.

The test verifies the dimension and the inventory through the server, never
through the agent's own summary.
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

# Same legacy live server as tame_test.py: RCON 25575 in testserver/ (OPS-6).
SERVER_DIR = ROOT / "testserver"

BOT = "BlazeBot"


def cmd(command: str) -> str:
    return rcon("127.0.0.1", 25575, "aibrain-test", command, 25)


def status() -> tuple[str, tuple[str, str, str] | None, str]:
    line = cmd("aibrain status")
    dim = re.search(r"Dim (\S+)", line)
    pos = re.search(r"Pos (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)", line)
    position = (pos.group(1), pos.group(2), pos.group(3)) if pos else None
    return (
        dim.group(1) if dim else "",
        position,
        line,
    )


def wait_agent(timeout: float = 300.0) -> str:
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        raw = cmd("aibrain agent").strip()
        parts = [part.strip() for part in raw.split("||")]
        state = parts[0].replace("AGENT", "").strip() if parts else ""
        last = "||".join(parts[2:]).strip() if len(parts) >= 3 else ""
        if state == "idle" and (last.startswith("OK agent:") or last.startswith("FAIL agent:")):
            return last
        time.sleep(3)
    return last or "timeout"


def run_task(prompt: str, timeout: float = 300.0) -> str:
    print(f"\n>> {prompt[:160]}")
    print(cmd(f"aibrain task {prompt}").strip())
    result = wait_agent(timeout)
    print(f"<< {result[:300]}")
    return result


def run_checks() -> int:
    checks: list[tuple[str, bool, str]] = []

    print("== setup ==")
    for command in [
        "difficulty normal",
        "time set day",
        f"aibrain spawn {BOT}",
        "fill 8 -61 -2 14 -55 2 minecraft:air",
        "fill 9 -60 0 12 -60 0 minecraft:obsidian",
        "fill 9 -56 0 12 -56 0 minecraft:obsidian",
        "fill 9 -59 0 9 -57 0 minecraft:obsidian",
        "fill 12 -59 0 12 -57 0 minecraft:obsidian",
        "fill 10 -59 0 11 -57 0 minecraft:nether_portal[axis=x]",
        f"give {BOT} minecraft:iron_sword 1",
        f"give {BOT} minecraft:bow 1",
        f"give {BOT} minecraft:arrow 32",
        f"item replace entity {BOT} armor.chest with minecraft:diamond_chestplate",
        f"item replace entity {BOT} armor.head with minecraft:diamond_helmet",
        f"item replace entity {BOT} armor.legs with minecraft:diamond_leggings",
        f"item replace entity {BOT} armor.feet with minecraft:diamond_boots",
    ]:
        print(f"  {command} -> {cmd(command).strip()[:70]}")

    result = run_task(
        "A nether portal stands at 10 -60 0. Walk into it with enter_portal and wait until the "
        "dimension changes. Then report your dimension and position. Do not fight anything yet.",
        240,
    )
    dim, pos, line = status()
    checks.append(("agent reached the nether", "the_nether" in dim, f"dim={dim}"))
    checks.append(("agent reported stage A", result.startswith("OK agent:"), result[:80]))

    if "the_nether" in dim and pos:
        x, y, z = (float(value) for value in pos)
        print(f"\n== nether position {x:.1f} {y:.1f} {z:.1f} ==")
        # A nether arrival platform over a lava sea is a death trap: fireballs
        # knock the bot off. Build a small sealed arena around the arrival point.
        for command in [
            f"execute at {BOT} run fill ~-4 ~-1 ~-4 ~4 ~-1 ~4 minecraft:stone",
            f"execute at {BOT} run fill ~-4 ~ ~-4 ~-4 ~3 ~4 minecraft:stone",
            f"execute at {BOT} run fill ~4 ~ ~-4 ~4 ~3 ~4 minecraft:stone",
            f"execute at {BOT} run fill ~-4 ~ ~-4 ~4 ~3 ~-4 minecraft:stone",
            f"execute at {BOT} run fill ~-4 ~ ~4 ~4 ~3 ~4 minecraft:stone",
            f"execute at {BOT} run fill ~-4 ~3 ~-4 ~4 ~3 ~4 minecraft:stone",
        ]:
            print(f"  arena -> {cmd(command).strip()[:50]}")
        # Blazes are the real source of blaze rods. Spawn them next to the bot
        # instead of searching a fortress; fortress discovery is not solved yet.
        for command in [
            f"execute at {BOT} run summon minecraft:blaze ~2 ~ ~",
            f"execute at {BOT} run summon minecraft:blaze ~-2 ~ ~1",
        ]:
            print(f"  {command} -> {cmd(command).strip()[:60]}")
        print(f"  blazes alive -> {cmd('execute if entity @e[type=minecraft:blaze] run summon minecraft:marker 0 0 0').strip()[:60]}")

        result = run_task(
            "Two blazes are next to you. They fly, so fight them with shoot (bow) instead of melee. "
            "Defeat both, collect their blaze rod drops, then report how many minecraft:blaze_rod you carry.",
            300,
        )
        inventory = cmd(f"data get entity {BOT} Inventory")
        rods = 0
        for compound in re.findall(r"\{[^{}]*\}", inventory):
            if 'id: "minecraft:blaze_rod"' in compound:
                match = re.search(r"count:\s*(\d+)", compound)
                if match:
                    rods += int(match.group(1))
        checks.append(("blaze rods in inventory", rods > 0, f"rods={rods}"))
        checks.append(("agent reported stage B", result.startswith("OK agent:"), result[:80]))
        print(f"\ninventory: {inventory[:300]}")
    else:
        checks.append(("blaze rods in inventory", False, "never reached the nether"))

    print("\n== result ==")
    failed = 0
    for name, ok, detail in checks:
        print(("  PASS  " if ok else "  FAIL  ") + name + f"  [{detail}]")
        failed += 0 if ok else 1
    print(f"\n{len(checks) - failed}/{len(checks)} checks passed")
    return 1 if failed else 0


def main() -> int:
    try:
        with server_lock("blaze", SERVER_DIR):
            return run_checks()
    except ServerBusy as busy:
        print(f"{busy.message}; refusing to start", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
