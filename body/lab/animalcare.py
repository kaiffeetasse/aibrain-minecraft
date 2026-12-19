"""B7.4: Kuehe zuechten, Huehner fuettern und einen Wolf zaehmen."""
from __future__ import annotations

import re
import time

from talk import BOT, amount, ask, prepare


def animals(lab, kind: str) -> int:
    answer = lab.rc(f"execute if entity @e[type=minecraft:{kind}]")[0]
    match = re.search(r"[Cc]ount: (\d+)", answer)
    return int(match[1]) if match else 0


def breed(lab) -> dict:
    kai = prepare(lab)
    lab.rc("summon minecraft:cow 4 -60 6", "summon minecraft:cow 5 -60 6",
           f"give {BOT} minecraft:wheat 4")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "züchte die kühe", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    cows = animals(lab, "cow")
    return {"ok": accepted is not None and done and cows >= 3, "accepted": accepted, "done": done,
            "cows": cows, "seconds": round(time.time() - start, 1)}


def feed(lab) -> dict:
    kai = prepare(lab)
    lab.rc("summon minecraft:chicken 5 -60 5", "summon minecraft:chicken 6 -60 5",
           f"give {BOT} minecraft:wheat_seeds 2")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "fütter die hühner", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    left = amount(lab, BOT, "wheat_seeds")
    return {"ok": accepted is not None and done and left == 0, "accepted": accepted, "done": done,
            "seeds": left, "seconds": round(time.time() - start, 1)}


def tame(lab) -> dict:
    kai = prepare(lab)
    lab.rc("summon minecraft:wolf 5 -60 5", f"give {BOT} minecraft:bone 16")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "zähm den wolf", "On it")
    done = kai.wait_for("Tamed", 60, heard)
    time.sleep(1)
    data = lab.rc("data get entity @e[type=minecraft:wolf,limit=1]")[0]
    tamed = bool(re.search(r"Owner|Tame", data))
    return {"ok": accepted is not None and done and tamed, "accepted": accepted, "done": done,
            "tamed": tamed, "seconds": round(time.time() - start, 1)}


SCENES = {"Züchten": breed, "Füttern": feed, "Zähmen": tame}
