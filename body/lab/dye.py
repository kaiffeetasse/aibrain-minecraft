"""E2.5: Aus einem Mohn wird roter Farbstoff gecraftet und gebracht."""
from __future__ import annotations

import time

from talk import BOT, KAI, amount, ask, prepare


def dye(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        lab.rc(f"give {BOT} minecraft:poppy 1")
        time.sleep(1)
        heard, start = len(kai.heard), time.time()
        accepted = ask(kai, sentence, "On it")
        done = kai.wait_for("Completed", 60, heard)
        time.sleep(2)
        got = amount(lab, KAI, "red_dye")
        return {"ok": accepted is not None and done and got >= 1, "accepted": accepted, "done": done,
                "kai_has": got, "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"Deutsch": dye("mach mir rote farbe"), "Englisch": dye("make me red dye")}
