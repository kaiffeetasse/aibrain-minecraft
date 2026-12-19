"""B2.3: "go to the cow" / "geh zur kuh" laeuft zu der Kuh."""
from __future__ import annotations

import time

from talk import BOT, ask, prepare
from wait import where


def go(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        lab.rc("summon minecraft:cow -10 -60 10 {NoAI:1b}")
        time.sleep(1)
        heard, start = len(kai.heard), time.time()
        accepted = ask(kai, sentence, "On it")
        done = kai.wait_for("Completed", 60, heard)
        x, _, z = where(lab, BOT)
        distance = abs(x + 10) + abs(z - 10)
        return {"ok": accepted is not None and done and distance <= 5, "accepted": accepted, "done": done,
                "bot": [round(x, 1), round(z, 1)], "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"Deutsch": go("geh zur kuh"), "Englisch": go("go to the cow")}
