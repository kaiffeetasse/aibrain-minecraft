"""B3.2: Zwei Zombies gehen auf Kai los. Der Bot hat ein Schwert, besiegt beide und trifft Kai nie.
Die Zombies schlagen mit Schaden 0 und koennen Kai nichts tun. So zeigt Kais Leben, ob der Bot ihn getroffen hat.
Schwaeche aus dem Summon-NBT reichte dafuer nicht: Kai verlor dann je Schlag 2,5, so viel wie ein Zombie auf leicht."""
from __future__ import annotations

import re
import time

from talk import BOT, KAI, ask, prepare

FIGHT = 90  # Sekunden fuer beide
ZOMBIE = ('{attributes:[{id:"minecraft:generic.attack_damage",base:0.0d}],'
          'ArmorItems:[{},{},{},{id:"minecraft:leather_helmet",count:1}],PersistenceRequired:1b,CanPickUpLoot:0b}')


def count(lab, kind: str) -> int:
    match = re.search(r"count: (\d+)", lab.rc(f"execute if entity @e[type=minecraft:{kind}]")[0])
    return int(match[1]) if match else 0


def health(lab) -> float:
    match = re.search(r"(-?\d+(?:\.\d+)?)f", lab.rc(f"data get entity {KAI} Health")[0])
    return float(match[1]) if match else -1.0


def two_zombies(lab) -> dict:
    kai = prepare(lab)  # Kai steht bei 12 -60 0
    lab.rc(f"give {BOT} minecraft:iron_sword", "gamerule naturalRegeneration false",
           f"effect give {KAI} minecraft:instant_health 1 4 true")
    asked = ask(kai, "beschütz mich", "Mache ich")
    time.sleep(4)  # er kommt zu Kai
    before = health(lab)
    lab.rc("difficulty easy", "summon minecraft:cow 12 -60 -3",
           f"summon minecraft:zombie 13 -60 1 {ZOMBIE}", f"summon minecraft:zombie 13 -60 -1 {ZOMBIE}")
    start, lowest = time.time(), before
    while count(lab, "zombie") and time.time() - start < FIGHT:
        lowest = min(lowest, health(lab))
        time.sleep(0.5)
    seconds = round(time.time() - start, 1)
    lowest = min(lowest, health(lab))
    left, cows = count(lab, "zombie"), count(lab, "cow")
    lab.rc("gamerule naturalRegeneration true", "difficulty peaceful")
    return {"ok": asked is not None and left == 0 and cows == 1 and lowest >= before,
            "asked": asked, "zombies_left": left, "cow": cows, "kai_before": before, "kai_lowest": lowest,
            "seconds": seconds}


SCENES = {"zwei Zombies": two_zombies}
