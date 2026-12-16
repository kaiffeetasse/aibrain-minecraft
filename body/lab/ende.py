#!/usr/bin/env python3
"""Probe im echten End: Drache, zehn Kristalle und der ganze Auftrag @gamer. Zählt nicht für den Skilltree.

  cd body && ./gradlew labCommands
  python3 lab/ende.py                # mit Bogen und 64 Pfeilen
  python3 lab/ende.py --ohne-bogen --minutes 10
"""
from __future__ import annotations

import argparse
import re
import signal
import sys
import time

from crystal import ARMOR, KIT
from portal import BOT, send, where
from world import Lab

END = "execute in minecraft:the_end run "
EXTRA = ("iron_pickaxe", "ender_pearl 4", *["white_bed"] * 10)


def count(answer: str) -> int:
    """Erste Zahl einer Serverantwort, ohne Zahl ist es keiner."""
    match = re.search(r"\d+", answer)
    return int(match[0]) if match else 0


def trial(lab, bow: bool, minutes: float) -> int:
    lab.rc("difficulty easy", "gamerule doMobSpawning true", f"clear {BOT}",
           f"{END}forceload add -64 -64 63 63", f"{END}forceload add 64 -16 111 15")
    time.sleep(15)
    # Die Plattform, auf der jeder Spieler im End ankommt.
    lab.rc(f"{END}fill 98 48 -2 102 48 2 minecraft:obsidian", f"{END}fill 98 49 -2 102 52 2 minecraft:air")
    kit = [item for item in KIT if bow or not item.startswith(("bow", "arrow"))]
    lab.rc(*(f"give {BOT} minecraft:{item}" for item in (*kit, *EXTRA)),
           *(f"item replace entity {BOT} armor.{slot} with minecraft:{item}" for slot, item in ARMOR.items()),
           f"item replace entity {BOT} weapon.offhand with minecraft:shield", f"{END}tp {BOT} 100 49 0")
    time.sleep(8)
    deaths, start, shown = lab.deaths(BOT), time.time(), None
    send(lab, "@gamer")
    while True:
        left = count(lab.rc(f"{END}execute if entity @e[type=minecraft:end_crystal]")[0])
        dead, seconds = lab.deaths(BOT) > deaths, time.time() - start
        over = dead or not left or seconds > minutes * 60
        if left != shown or over:
            print(f"{seconds:4.0f}s: {left} Kristalle, Leben {lab.number(BOT, 'Health'):.0f}, "
                  f"Ort {[round(n) for n in where(lab)[1]]}{', gestorben' if dead else ''}", flush=True)
            shown = left
        if over:
            return left
        time.sleep(1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ohne-bogen", action="store_true")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    with Lab() as lab:
        return 1 if trial(lab, not args.ohne_bogen, args.minutes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
