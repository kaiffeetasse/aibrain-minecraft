"""M1.2: stehendes Ziel auf 10, 20 und 30 Bloecke mit dem Bogen treffen."""
from __future__ import annotations

import re
import time

from portal import send

BOT = "LabBot"
GROUND = -60
TIMEOUT = 20
DISTANCES = (10, 20, 30)


def hits(lab) -> int:
    answer = lab.rc(f"scoreboard players get {BOT} labTarget")[0]
    match = re.search(r"has (\d+)", answer)
    return int(match[1]) if match else 0


def judge(before: int, after: int, arrows_before: int, arrows_after: int) -> dict:
    return {"ok": after > before and arrows_after < arrows_before,
            "target_hits": after - before, "arrows_shot": arrows_before - arrows_after}


def scene(distance: int):
    def play(lab) -> dict:
        send(lab, "@stop")
        lab.rc("difficulty peaceful", "kill @e[type=!player]", "kill @e[type=arrow]", "time set day",
               f"clear {BOT}", f"tp {BOT} 0 {GROUND} 0 0 0",
               "fill -2 -61 -2 2 -61 40 minecraft:grass_block",
               "fill -2 -60 -2 2 -55 40 minecraft:air",
               f"setblock 0 {GROUND} {distance} minecraft:target",
               "scoreboard objectives add labTarget minecraft.custom:minecraft.target_hit",
               f"scoreboard players set {BOT} labTarget 0",
               f"give {BOT} minecraft:bow", f"give {BOT} minecraft:arrow 8")
        time.sleep(2)
        before = hits(lab)
        arrows_before = int(re.search(r"Found (\d+)", lab.rc(f"clear {BOT} minecraft:arrow 0")[0])[1])
        send(lab, f"@shoot 0 {GROUND} {distance}")
        start = time.time()
        while time.time() - start < TIMEOUT and hits(lab) <= before:
            time.sleep(0.3)
        after = hits(lab)
        arrows_after = int(re.search(r"Found (\d+)", lab.rc(f"clear {BOT} minecraft:arrow 0")[0])[1])
        send(lab, "@stop")
        return {**judge(before, after, arrows_before, arrows_after), "distance": distance,
                "seconds": round(time.time() - start, 1)}
    return play


SCENES = {f"{distance} Blöcke": scene(distance) for distance in DISTANCES}

MOVE_TIMEOUT = 15


def judge_moving(killed: bool, arrows_before: int, arrows_after: int) -> dict:
    return {"ok": killed and arrows_after < arrows_before,
            "killed": killed, "arrows_shot": arrows_before - arrows_after}


def moving_skeleton(lab) -> dict:
    send(lab, "@stop")
    lab.rc("difficulty easy", "kill @e[type=!player]", "kill @e[type=arrow]", "time set 18000",
           f"clear {BOT}", f"tp {BOT} 0 {GROUND} 0 0 0",
           "fill -20 -61 -5 20 -61 25 minecraft:grass_block",
           "fill -20 -60 -5 20 -55 25 minecraft:air",
           f"give {BOT} minecraft:bow", f"give {BOT} minecraft:arrow 8",
           'summon minecraft:skeleton -10 -60 15 {Tags:["moving"],NoAI:1b,NoGravity:1b,'
           'Motion:[0.3d,0.0d,0.0d],Health:1.0f,PersistenceRequired:1b}')
    time.sleep(2)
    alive = lambda: "passed" in lab.rc("execute if entity @e[type=skeleton,tag=moving]")[0]
    spawned = alive()
    arrows_before = int(re.search(r"Found (\d+)", lab.rc(f"clear {BOT} minecraft:arrow 0")[0])[1])
    send(lab, "@shootmob")
    start = time.time()
    while spawned and time.time() - start < MOVE_TIMEOUT and alive():
        time.sleep(0.2)
    killed = spawned and not alive()
    arrows_after = int(re.search(r"Found (\d+)", lab.rc(f"clear {BOT} minecraft:arrow 0")[0])[1])
    send(lab, "@stop")
    lab.rc("kill @e[type=skeleton,tag=moving]")
    return {**judge_moving(killed, arrows_before, arrows_after), "spawned": spawned,
            "seconds": round(time.time() - start, 1)}


MOVING = {"laufendes Skelett": moving_skeleton}
