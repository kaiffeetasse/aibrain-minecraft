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
