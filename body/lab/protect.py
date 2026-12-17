"""B19.2: Ein Glashaus steht zwischen Bot und Ziel. Der Bot geht aussen herum und laesst es stehen."""
from __future__ import annotations

import time

import talk

BOT = talk.BOT
GROUND = -60
X0, X1, Z0, Z1, TOP = 4, 8, -8, 8, GROUND + 4


def blocks() -> list[tuple[int, int, int, str]]:
    """Boden und Dach aus Brettern, Waende aus Glas."""
    out = []
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            out.append((x, GROUND, z, "oak_planks"))
            out.append((x, TOP, z, "oak_planks"))
    for y in range(GROUND + 1, TOP):
        for x in range(X0, X1 + 1):
            for z in range(Z0, Z1 + 1):
                if x in (X0, X1) or z in (Z0, Z1):
                    out.append((x, y, z, "glass"))
    return out


BLOCKS = blocks()
BUILD = (
    f"fill {X0} {GROUND} {Z0} {X1} {GROUND} {Z1} minecraft:oak_planks",
    f"fill {X0} {TOP} {Z0} {X1} {TOP} {Z1} minecraft:oak_planks",
    f"fill {X0} {GROUND + 1} {Z0} {X1} {TOP - 1} {Z0} minecraft:glass",
    f"fill {X0} {GROUND + 1} {Z1} {X1} {TOP - 1} {Z1} minecraft:glass",
    f"fill {X0} {GROUND + 1} {Z0} {X0} {TOP - 1} {Z1} minecraft:glass",
    f"fill {X1} {GROUND + 1} {Z0} {X1} {TOP - 1} {Z1} minecraft:glass",
)


def count(lab) -> int:
    """Zaehlt die Hausbloecke auf dem Server."""
    lab.rc("scoreboard objectives add labCount dummy")
    lab.rc(f"scoreboard players set {BOT} labCount 0")
    for x, y, z, block in BLOCKS:
        lab.rc(f"execute if block {x} {y} {z} minecraft:{block} run scoreboard players add {BOT} labCount 1")
    answer = lab.rc(f"scoreboard players get {BOT} labCount")[0]
    return int(answer.split(" has ")[1].split(" ")[0])


def around_house(lab) -> dict:
    kai = talk.prepare(lab)
    lab.rc(*BUILD)
    before = count(lab)
    heard, start = len(kai.heard), time.time()
    talk.ask(kai, "komm her", "Mache ich")
    done = kai.wait_for("Fertig", 90, heard)
    time.sleep(1)
    after = count(lab)
    distance = abs(lab.number(BOT, "Pos[0]") - 12) + abs(lab.number(BOT, "Pos[2]"))
    return {"ok": done and before > 0 and after == before and distance <= 6,
            "done": done, "before": before, "after": after, "distance": round(distance, 1),
            "seconds": round(time.time() - start, 1)}


SCENES = {"Haus im Weg": around_house}
