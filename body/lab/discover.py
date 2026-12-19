"""B2.5: Gegend erkunden und ein Dorf in der Naehe finden."""
from __future__ import annotations

import math
import time

from talk import BOT, ask, prepare
from wait import where


def explore(lab) -> dict:
    kai = prepare(lab)
    start_pos = where(lab, BOT)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "erkunde die gegend", "On it")
    found = kai.wait_for("Explored", 90, heard)
    time.sleep(1)
    moved = round(math.dist(where(lab, BOT), start_pos), 1)
    return {"ok": accepted is not None and found is not None and moved >= 15, "accepted": accepted,
            "done": found is not None, "moved": moved, "seconds": round(time.time() - start, 1)}


def village(lab) -> dict:
    kai = prepare(lab)
    lab.rc("summon minecraft:villager 15 -60 10 {NoAI:1b}", "summon minecraft:villager 17 -60 10 {NoAI:1b}")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "such ein dorf", "On it")
    found = kai.wait_for("Found a village", 90, heard)
    time.sleep(1)
    pos = where(lab, BOT)
    near = math.hypot(pos[0] - 16.5, pos[2] - 10.5) <= 4
    return {"ok": accepted is not None and found is not None and near, "accepted": accepted,
            "done": found is not None, "near": near, "bot": [round(n, 1) for n in pos],
            "seconds": round(time.time() - start, 1)}


SCENES = {"Erkunden": explore, "Dorf": village}
