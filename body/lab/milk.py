"""B7.3: Eine Kuh auf Zuruf melken."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare


def milk(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        lab.rc("summon minecraft:cow 5 -60 5", f"give {BOT} minecraft:bucket 1")
        time.sleep(1)
        heard, start = len(kai.heard), time.time()
        accepted = ask(kai, sentence, "On it")
        done = kai.wait_for("Completed", 60, heard)
        time.sleep(1)
        got = amount(lab, BOT, "milk_bucket")
        return {"ok": accepted is not None and done and got >= 1, "accepted": accepted, "done": done,
                "milk": got, "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"Deutsch": milk("melk die kuh"), "Englisch": milk("milk the cow")}
