#!/usr/bin/env python3
"""Schnelle Geländesonde per RCON: oberste feste Blockhöhe je Säule (batch, eine Verbindung)."""
from __future__ import annotations
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rcon  # noqa: E402  (F-128: eine Sitzung unter `console_lock`, Ziel über `rcon.target`)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("x0", type=int)
    parser.add_argument("x1", type=int)
    parser.add_argument("z0", type=int)
    parser.add_argument("z1", type=int)
    parser.add_argument("ytop", type=int, nargs="?", default=70)
    parser.add_argument("ybot", type=int, nargs="?", default=50)
    parser.add_argument("--host", default=None)
    args = parser.parse_args()
    x0, x1, z0, z1, ytop, ybot = args.x0, args.x1, args.z0, args.z1, args.ytop, args.ybot
    # F-128: der eigene Socket hätte den console_lock umgangen; diese Sitzung hält ihn.
    with rcon.session(args.host) as console:
        for z in range(z0, z1 + 1):
            row = []
            for x in range(x0, x1 + 1):
                top = "-"
                for y in range(ytop, ybot - 1, -1):
                    out = console.run(f"execute if block {x} {y} {z} minecraft:air")
                    if "Test failed" in out:
                        b = console.run(f"data get block {x} {y} {z}")
                        top = f"{y}:{b.split('has the following block data')[-1][:40].strip()}"
                        break
                row.append(f"x{x}={top}")
            print(f"z{z}: " + " | ".join(row))


if __name__ == "__main__":
    main()
