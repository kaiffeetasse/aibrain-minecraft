"""B6.3: Weizen ernten und Samen auf leeres Farmland saeen."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare

FIELD = (
    "fill 5 -61 5 7 -61 5 minecraft:farmland[moisture=7]",
    "setblock 5 -61 4 minecraft:water",
)


def harvest(lab) -> dict:
    kai = prepare(lab)
    lab.rc(*FIELD, "fill 5 -60 5 7 -60 5 minecraft:wheat[age=7]")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "ernte den weizen", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    got = amount(lab, BOT, "wheat")
    return {"ok": accepted is not None and done and got >= 2, "accepted": accepted, "done": done,
            "wheat": got, "seconds": round(time.time() - start, 1)}


def plant(lab) -> dict:
    kai = prepare(lab)
    lab.rc(*FIELD, f"give {BOT} minecraft:wheat_seeds 3", f"give {BOT} minecraft:iron_hoe")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "pflanz die samen ein", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    grown = sum("passed" in lab.rc(f"execute if block {x} -60 5 minecraft:wheat")[0] for x in (5, 6, 7))
    return {"ok": accepted is not None and done and grown >= 1, "accepted": accepted, "done": done,
            "wheat_blocks": grown, "seconds": round(time.time() - start, 1)}


SCENES = {"Weizen ernten": harvest, "Samen saeen": plant}
