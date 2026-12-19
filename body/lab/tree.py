"""E1.4: "fäll einen baum" fällt sofort einen Baum, ohne nach der Menge zu fragen."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare

TREE = ("fill 6 -60 -6 6 -57 -4 minecraft:oak_log",)


def chop(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        lab.rc(*TREE)
        time.sleep(1)
        start = time.time()
        accepted = ask(kai, sentence, "On it")
        logs = 0
        while time.time() - start < 60:
            logs = amount(lab, BOT, "oak_log")
            if logs >= 3:
                break
            time.sleep(0.5)
        return {"ok": accepted is not None and logs >= 3, "accepted": accepted, "logs": logs,
                "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"Deutsch": chop("fäll einen baum"), "Englisch": chop("chop down a tree")}
