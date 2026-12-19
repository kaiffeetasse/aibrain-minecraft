"""U2.2: wenig Leben und ein Gegner: weglaufen, einmauern, heilen, weiter."""
from __future__ import annotations

import math
import time

from portal import BOT, send, where

TIMEOUT = 150
AWAY = 8           # so weit muss er vor dem Einmauern vom Start weg sein
LOW = 10           # bis hierhin gilt er als verletzt (Wounded.LOW)
CONTINUE = 5       # so weit muss er nach dem Heilen wieder laufen
WALL_BLOCKS = 4    # so viele Bloecke stehen um ihn herum, wenn er eingemauert ist
KIT = ("diamond_pickaxe", "diamond_sword", "cobblestone 32", "cooked_beef 16")
ZOMBIE = "summon minecraft:zombie 8 -60 0 {PersistenceRequired:1b}"


def judge(died: bool, away: bool, walled: bool, healed: bool, continued: bool) -> dict:
    ok = not died and away and walled and healed and continued
    return {"ok": ok, "died": died, "away": away, "walled": walled, "healed": healed, "continued": continued}


def wall_around(lab, pos) -> int:
    x, y, z = math.floor(pos[0]), math.floor(pos[1] + 0.01), math.floor(pos[2])
    count = 0
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for dy in (0, 1):
            line = lab.rc(f"execute if block {x + dx} {y + dy} {z + dz} minecraft:cobblestone")[0]
            if "passed" in line:
                count += 1
    return count


def retreat_and_heal(lab) -> dict:
    send(lab, "@stop")
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "time set 18000", f"clear {BOT}",
           "fill -40 -61 -40 40 -61 40 minecraft:grass_block",
           "fill -40 -60 -40 40 -55 40 minecraft:air",
           f"tp {BOT} 0 -60 0 0 0", f"effect clear {BOT}",
           f"effect give {BOT} minecraft:instant_health 1 10 true")
    time.sleep(2)
    # Heilung aus, damit er bis zur Mauer wirklich verletzt bleibt (wie im echten Lauf).
    lab.rc("difficulty easy", "gamerule naturalRegeneration false",
           f"effect clear {BOT}",
           *(f"give {BOT} minecraft:{item}" for item in KIT),
           ZOMBIE)
    time.sleep(2)
    lab.rc(f"damage {BOT} 15 minecraft:generic")
    deaths, start = lab.deaths(BOT), time.time()
    start_pos = where(lab)[1][:]
    away = walled = healed = continued = died = False
    wall_pos = None
    health_max = 0.0
    send(lab, "@gamer")
    while time.time() - start < TIMEOUT and not died:
        time.sleep(0.5)
        pos = where(lab)[1]
        if not away and math.dist(pos, start_pos) >= AWAY:
            away = True
        health = lab.number(BOT, "Health")
        if not walled and wall_around(lab, pos) >= WALL_BLOCKS:
            walled, wall_pos = True, pos[:]
            lab.rc("gamerule naturalRegeneration true")
        if walled:
            health_max = max(health_max, health)
            if not healed and health > LOW:
                healed = True
            if healed and math.dist(pos, wall_pos) >= CONTINUE:
                continued = True
                break
        died = lab.deaths(BOT) > deaths
    send(lab, "@stop")
    lab.rc("difficulty peaceful", "gamerule naturalRegeneration true", "kill @e[type=zombie]")
    return {**judge(died, away, walled, healed, continued), "seconds": round(time.time() - start, 1),
            "health": round(health_max, 1)}


SCENES = {"Rueckzug und heilen": retreat_and_heal}
