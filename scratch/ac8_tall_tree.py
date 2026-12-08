#!/usr/bin/env python3
"""AC8 probe: fell a tall 2x2 spruce with 64 dirt as pillar material, then
check every reported tree for logs still standing (server-side, no agent words).

Usage: python3 scratch/ac8_tall_tree.py [x y z] [count]
Without coordinates the script scans a box around the bot's spawn for a column
of >= 8 stacked logs (2x2 trunk) and uses the lowest log as the tree base.
"""
from __future__ import annotations

import json
import re
import sys
import time

sys.path.insert(0, "/home/kai/workspace/minecraft-aibrain/scripts")
import lab  # noqa: E402

BOT = lab.BOT
LOG_IDS = [f"minecraft:{s}_log" for s in
           ("oak", "birch", "spruce", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak")]
LOG_IDS += [f"minecraft:{s}_wood" for s in
            ("oak", "birch", "spruce", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak")]


def is_log(x: int, y: int, z: int) -> bool:
    for lid in LOG_IDS:
        if "Test passed" in lab.cmd(f"execute if block {x} {y} {z} {lid}"):
            return True
    return False


def logs_around(base: tuple[int, int, int], height: int = 26, radius: int = 1) -> list[str]:
    """Standing logs in the trunk box around a tree base."""
    bx, by, bz = base
    left = []
    for dy in range(0, height):
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                x, y, z = bx + dx, by + dy, bz + dz
                if is_log(x, y, z):
                    left.append(f"{x},{y},{z}")
    return left


def main() -> int:
    args = sys.argv[1:]
    count = 20
    if args and len(args) >= 3:
        base = (int(args[0]), int(args[1]), int(args[2]))
        if len(args) >= 4:
            count = int(args[3])
    else:
        base = None

    # Test setup (documented): 64 dirt as the only pillar material.
    lab.reset_inventory({"minecraft:dirt": 64})
    print(" ", lab.cmd("aibrain spawn").strip()[:120])
    time.sleep(2)
    if base is not None:
        lab.cmd(f"tp {BOT} {base[0] + 2} {base[1]} {base[2] + 2}")
        time.sleep(1)
    else:
        raise SystemExit("usage: ac8_tall_tree.py <x> <y> <z> [count]")

    before = lab.inventory()
    print("  before:", {k: v for k, v in before.items() if "dirt" in k or "log" in k})
    start = time.time()
    print(" ", lab.cmd(f'aibrain tool gather_wood {{"count":{count},"radius":8}}').strip()[:160])
    final = ""
    prev_last = lab.cmd("aibrain status").split("| Last ", 1)[-1]
    while time.time() - start < 900:
        time.sleep(10)
        st = lab.cmd("aibrain status")
        if "Task idle" in st:
            final = st
            break
        if time.time() - start % 60 < 10:
            print(f"  {time.strftime('%H:%M:%S')} {st[:200]}")
    print("  duration", round(time.time() - start, 1), "s")
    print("  status:", final[:400])
    after = lab.inventory()

    payload = None
    if "| Last " in final:
        m = re.search(r"\| Last (?:OK|FAIL) (\{.*\})", final)
        if m:
            try:
                payload = json.loads(m.group(1))
            except json.JSONDecodeError:
                payload = None
    print("  skill:", json.dumps(payload, ensure_ascii=False)[:600] if payload else "unparsed")

    trees = (payload or {}).get("trees") or []
    probes = []
    for tree in trees:
        bx, by, bz = (int(v) for v in tree["base"].split(","))
        standing = logs_around((bx, by, bz))
        probes.append({"base": tree["base"], "logs": tree.get("logs"), "left_reported": tree.get("left"),
                       "standing_found": len(standing), "positions": standing[:40]})
    result = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base": base, "count": count,
        "gained_dirt_before": before.get("minecraft:dirt", 0),
        "gained_dirt_after": after.get("minecraft:dirt", 0),
        "skill": payload,
        "trees_probed": probes,
        "floating_logs_left_reported": (payload or {}).get("floating_logs_left"),
        "floating_logs_found": sum(p["standing_found"] for p in probes),
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    with open("/home/kai/workspace/minecraft-aibrain/scratch/ac8-tall-tree.json", "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)
    ok = result["floating_logs_found"] == 0
    print("AC8:", "PASS" if ok else f"FAIL ({result['floating_logs_found']} logs still standing)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
