"""B19.5: Tuer oeffnen und Hebel umlegen auf Zuruf, gemessen auf dem Server."""
from __future__ import annotations

import time

from talk import ask, prepare


def door(lab) -> dict:
    kai = prepare(lab)
    lab.rc("setblock 5 -60 5 minecraft:oak_door[half=lower]",
           "setblock 5 -59 5 minecraft:oak_door[half=upper]")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "mach die tür auf", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    open_ = "passed" in lab.rc("execute if block 5 -60 5 minecraft:oak_door[half=lower,open=true]")[0]
    return {"ok": accepted is not None and done and open_, "accepted": accepted, "done": done,
            "open": open_, "seconds": round(time.time() - start, 1)}


def lever(lab) -> dict:
    kai = prepare(lab)
    lab.rc("setblock 5 -60 5 minecraft:lever[face=floor]")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "leg den hebel um", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    on = "passed" in lab.rc("execute if block 5 -60 5 minecraft:lever[face=floor,powered=true]")[0]
    return {"ok": accepted is not None and done and on, "accepted": accepted, "done": done,
            "powered": on, "seconds": round(time.time() - start, 1)}


SCENES = {"Tür": door, "Hebel": lever}
