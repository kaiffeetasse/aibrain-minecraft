"""E8.4: Schnellreise durch den Nether. Am Zielpunkt ist kein Platz, das Portal entsteht also ein Stück daneben."""
from __future__ import annotations

import math
import re
import time

BOT = "LabBot"
TIMEOUT = 120
TARGET = 100          # Zielpunkt im Nether, x und z
FLOOR = 65            # oberste Bodenschicht, der Bot steht eins darüber
FAR = 7               # so nah müssen fremde Portale am Ziel stehen
NETHER = "execute in minecraft:the_nether run "


def fill(radius: int, low: int, high: int, block: str) -> str:
    a, b = TARGET - radius, TARGET + radius
    return f"{NETHER}fill {a} {low} {a} {b} {high} {b} minecraft:{block}"


# Ein Raum aus Netherrack. Die Bedrock-Platte über dem Ziel lässt den Bot durch, aber kein Portal zu.
ROOM = [fill(30, low, low + 7, "netherrack") for low in range(FLOOR - 7, FLOOR + 17, 8)] + [
    fill(24, FLOOR + 1, FLOOR + 10, "air"), fill(8, FLOOR + 4, FLOOR + 4, "bedrock")]


def send(lab, command: str) -> None:
    (lab.client / "altoclef/command.txt").write_text(command)


def where(lab) -> tuple[str, list[float]]:
    dim, pos = lab.rc(f"data get entity {BOT} Dimension", f"data get entity {BOT} Pos")
    return dim.rsplit(":", 1)[-1].strip('" \n'), [float(n) for n in re.findall(r"(-?[\d.]+)d", pos)]


def judge(track: list[tuple[str, list[float]]]) -> dict:
    """Grün: wieder in der Oberwelt, und der letzte Ort im Nether lag weiter als FAR vom Ziel weg."""
    nether = [pos for dim, pos in track if dim == "the_nether"]
    distance = round(math.dist((nether[-1][0], nether[-1][2]), (TARGET, TARGET)), 1) if nether else 0
    arrived = bool(track) and track[-1][0] == "overworld"
    return {"ok": arrived and distance > FAR, "arrived": arrived, "distance": distance}


def room(lab) -> list[str]:
    low, high = TARGET - 32, TARGET + 32
    lab.rc(f"{NETHER}forceload add {low} {low} {high} {high}")
    lab.wait(lambda: "passed" in lab.rc(f"{NETHER}execute if loaded {low} 64 {low} if loaded {high} 64 {high}")[0],
             60, "Nether lädt nicht")
    return lab.rc(*ROOM)


def own_portal(lab) -> dict:
    send(lab, "@stop")
    lab.rc("difficulty peaceful", f"clear {BOT}")
    answers = room(lab)
    lab.rc(f"{NETHER}tp {BOT} {TARGET + 5} {FLOOR + 1} {TARGET}", f"give {BOT} minecraft:obsidian 10",
           f"give {BOT} minecraft:flint_and_steel", f"give {BOT} minecraft:diamond_pickaxe")
    lab.wait(lambda: where(lab)[0] == "the_nether", 20, f"Bot kommt nicht in den Nether: {answers}")
    time.sleep(5)
    send(lab, f"schnellreise {TARGET * 8} {TARGET * 8}")
    start, track = time.time(), [where(lab)]
    while time.time() - start < TIMEOUT and track[-1][0] == "the_nether":
        time.sleep(0.5)
        track.append(where(lab))
    return {**judge(track), "seconds": round(time.time() - start, 1)}


SCENES = {"kein Platz am Ziel": own_portal}
