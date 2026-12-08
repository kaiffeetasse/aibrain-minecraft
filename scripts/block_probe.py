#!/usr/bin/env python3
"""Independent block probe over RCON (TOK-2 AC8).

Why: a skill result is an agent statement. This script asks the server itself
(``execute store result score … if block``) how many matching blocks still stand
in a box around the reported tree bases, so "floating_logs_left 0" can be
checked against the world.

Usage:
  python3 scripts/block_probe.py --logs 603,105,562 604,105,563 --height 24
"""
from __future__ import annotations

import argparse
import json
import socket

import rcon  # local module

PLAYER = "AIBrain"
OBJECTIVE = "aibrain_probe"


class Session:
    """One RCON connection, reused: 300 commands over 300 connections is slow."""

    def __init__(self, host: str, port: int, password: str, timeout: float = 10.0) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.sock.sendall(rcon._pack(1, 3, password))
        request_id, _, _ = rcon._recv(self.sock)
        if request_id == -1:
            raise PermissionError("RCON authentication failed")

    def cmd(self, command: str) -> str:
        self.sock.sendall(rcon._pack(2, 2, command))
        _, _, payload = rcon._recv(self.sock)
        return payload

    def close(self) -> None:
        self.sock.close()


def score(session: Session, command: str) -> int:
    session.cmd(f"scoreboard players set {PLAYER} {OBJECTIVE} 0")
    session.cmd(command)
    raw = session.cmd(f"scoreboard players get {PLAYER} {OBJECTIVE}")
    digits = [part for part in raw.replace("\n", " ").split() if part.lstrip("-").isdigit()]
    return int(digits[0]) if digits else 0


def has_block(session: Session, x: int, y: int, z: int, block: str) -> bool:
    return score(session, f"execute store result score {PLAYER} {OBJECTIVE} "
                          f"if block {x} {y} {z} {block}") == 1


def count_logs(session: Session, base: tuple[int, int, int], height: int,
               radius: int = 1) -> dict:
    """Counts log-family blocks around a reported tree base.

    The report names the base of the trunk; a 2x2 jungle trunk reaches one block
    sideways, so the probe looks at a (2*radius+1)^2 column from base to base+height.
    """
    x0, y0, z0 = base
    per_block: dict[str, int] = {}
    cells = []
    blocks = ["jungle_log", "oak_log", "spruce_log", "birch_log", "acacia_log",
              "dark_oak_log", "mangrove_log", "cherry_log", "pale_oak_log",
              "jungle_wood", "oak_wood", "spruce_wood", "birch_wood", "acacia_wood",
              "dark_oak_wood", "mangrove_wood", "cherry_wood", "pale_oak_wood",
              "crimson_stem", "warped_stem"]
    for dx in range(-radius, radius + 1):
        for dz in range(-radius, radius + 1):
            for dy in range(0, height + 1):
                x, y, z = x0 + dx, y0 + dy, z0 + dz
                for block in blocks:
                    if has_block(session, x, y, z, block):
                        per_block[block] = per_block.get(block, 0) + 1
                        cells.append([x, y, z])
                        break
    return {"base": list(base), "logs_left": sum(per_block.values()),
            "by_block": per_block, "cells": cells[:20]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", nargs="*", default=[],
                        help="tree bases as x,y,z (repeatable)")
    parser.add_argument("--height", type=int, default=24)
    parser.add_argument("--radius", type=int, default=1)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(mcenv_port()))
    parser.add_argument("--password", default=__import__("os").environ.get("AIBRAIN_RCON_PASSWORD", "aibrain-test"))
    args = parser.parse_args()

    session = Session(args.host, args.port, args.password)
    session.cmd(f"scoreboard objectives add {OBJECTIVE} dummy")
    report = []
    for spec in args.logs:
        x, y, z = (int(part) for part in spec.split(","))
        report.append(count_logs(session, (x, y, z), args.height, args.radius))
    session.close()
    print(json.dumps({"trees": report, "logs_left_total": sum(t["logs_left"] for t in report)}, indent=1))
    return 0


def mcenv_port() -> str:
    import os
    return os.environ.get("AIBRAIN_RCON_PORT", "25575")


if __name__ == "__main__":
    raise SystemExit(main())
