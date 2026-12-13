#!/usr/bin/env python3
"""Escape a 1x2 shaft by carving a real staircase (mine 2 blocks per step, then walk).

The mod pathfinder can only jump 1 block and refuses 2-high walls, so the agent
has to carve the steps itself — like a player would. This is H2 ("Feststecken")
in practice: dig out and climb instead of teleporting.

Usage: PYTHONPATH= python3 scripts/climb_out.py --x 686 --y 58 --z -500 --dz 0 --dx 1 --steps 6
"""
from __future__ import annotations

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toolchain as T  # noqa: E402
import connector_target  # noqa: E402  (F-103/F-118)


def block(pos: tuple[int, int, int]) -> str:
    return str(T.call("/block", x=pos[0], y=pos[1], z=pos[2]).get("id", "?"))


def is_air(pos: tuple[int, int, int]) -> bool:
    bid = block(pos)
    return bid in ("minecraft:air", "minecraft:cave_air", "minecraft:void_air")


def mine(pos: tuple[int, int, int], timeout: float = 20.0) -> bool:
    if is_air(pos):
        return True
    T.call("/mine", x=pos[0], y=pos[1], z=pos[2])
    end = time.time() + timeout
    while time.time() < end:
        if is_air(pos):
            return True
        time.sleep(0.5)
    return False


def move(x: float, y: float, z: float, timeout: float = 15.0) -> bool:
    """/move walks straight but never jumps; the A* goto does step up one block."""
    T.call("/goto", x=int(x), y=int(y), z=int(z))
    end = time.time() + timeout
    while time.time() < end:
        pos = T.state().get("pos") or [x, y, z]
        if pos[1] >= y - 0.6 and abs(pos[0] - x) < 1.5 and abs(pos[2] - z) < 1.5:
            return True
        time.sleep(0.5)
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--x", type=int, required=True)
    ap.add_argument("--y", type=int, required=True)
    ap.add_argument("--z", type=int, required=True)
    ap.add_argument("--dx", type=int, default=1)
    ap.add_argument("--dz", type=int, default=0)
    ap.add_argument("--steps", type=int, default=6)
    connector_target.add_argument(ap)
    args = ap.parse_args()
    connector_target.target(args.port)
    connector_target.require_client()
    T.set_port(args.port or connector_target.default_port())

    for i in range(args.steps):
        x0, y0, z0 = args.x + i * args.dx, args.y + i, args.z + i * args.dz
        step_x, step_z = x0 + args.dx, z0 + args.dz
        # feet+1 = the block above this step, feet+2 = head room while jumping
        targets = [(step_x, y0 + 1, step_z), (step_x, y0 + 2, step_z), (x0, y0 + 2, z0)]
        for t in targets:
            before = block(t)
            ok = mine(t)
            print(f"[climb] step {i + 1}: mine {t} ({before}) -> {'air' if ok else 'STILL SOLID'}", flush=True)
            if not ok:
                return 1
        reached = move(step_x + 0.5, y0 + 1, step_z + 0.5)
        pos = T.state().get("pos")
        print(f"[climb] step {i + 1}: move -> {pos} ({'ok' if reached else 'FAILED'})", flush=True)
        if not reached:
            return 1
        T.call("/chat", text=f"Stufe {i + 1} geschafft.")
        time.sleep(0.5)
    print(f"[climb] fertig, pos={T.state().get('pos')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
