"""U3.2: Ein Zombie greift an, waehrend der Bot essen will. Er wehrt sich und ueberlebt."""
from __future__ import annotations

import re
import time

import eat

BOT = eat.BOT
TIMEOUT = 10
ZOMBIE = "summon minecraft:zombie 4 -60 0 {PersistenceRequired:1b}"


def zombies(lab) -> int:
    match = re.search(r"count: (\d+)", lab.rc("execute if entity @e[type=zombie]")[0])
    return int(match[1]) if match else 0


def judge(died: bool, bitten: bool, left: int, health: float) -> dict:
    return {"ok": not died and bitten and health > 0,
            "died": died, "bitten": bitten, "zombies_left": left, "health": health}


def attacked_while_eating(lab) -> dict:
    eat.prepare(lab)
    deaths, mark = lab.deaths(BOT), lab.mark()
    lab.rc(f"item replace entity {BOT} weapon.offhand with minecraft:air",
           f"damage {BOT} 3 minecraft:generic",
           "gamerule naturalRegeneration false", "difficulty easy",
           f"give {BOT} minecraft:cooked_rabbit 3", ZOMBIE)
    start, died = time.time(), False
    while time.time() - start < TIMEOUT:
        time.sleep(0.4)
        died = lab.deaths(BOT) > deaths
        if died:
            break
    lines = lab.lines(mark)
    bitten = any("biting=true" in line for line in lines)
    health = lab.number(BOT, "Health")
    left = zombies(lab)
    lab.rc("kill @e[type=zombie]", "gamerule naturalRegeneration true", "difficulty peaceful")
    return {**judge(died, bitten, left, health), "seconds": round(time.time() - start, 1)}


SCENES = {"Zombie beim Essen": attacked_while_eating}
