"""B19.4: 3x3 Loch graben, Steine wegraeumen und ein Loch mit Erde fuellen."""
from __future__ import annotations

import time

from talk import BOT, ask, prepare


def hole(lab) -> dict:
    kai = prepare(lab)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "grab hier ein 3x3 loch", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(1)
    a = "passed" in lab.rc("execute if block 12 -61 1 minecraft:air")[0]
    b = "passed" in lab.rc("execute if block 11 -61 0 minecraft:air")[0]
    return {"ok": accepted is not None and done and a and b, "accepted": accepted, "done": done,
            "corners_air": a and b, "seconds": round(time.time() - start, 1)}


def clear(lab) -> dict:
    kai = prepare(lab)
    lab.rc("fill 5 -60 5 6 -60 5 minecraft:stone", f"give {BOT} minecraft:iron_pickaxe")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "räum die steine da weg", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(1)
    a = "passed" in lab.rc("execute if block 5 -60 5 minecraft:air")[0]
    b = "passed" in lab.rc("execute if block 6 -60 5 minecraft:air")[0]
    return {"ok": accepted is not None and done and a and b, "accepted": accepted, "done": done,
            "both_air": a and b, "seconds": round(time.time() - start, 1)}


def fill(lab) -> dict:
    kai = prepare(lab)
    lab.rc("setblock 6 -61 5 minecraft:air", "setblock 6 -62 5 minecraft:air", f"give {BOT} minecraft:dirt 8")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "mach das loch zu", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(1)
    filled = "passed" in lab.rc("execute if block 6 -61 5 minecraft:dirt")[0]
    return {"ok": accepted is not None and done and filled, "accepted": accepted, "done": done,
            "filled": filled, "seconds": round(time.time() - start, 1)}


SCENES = {"3x3 Loch": hole, "Steine weg": clear, "Loch zu": fill}
