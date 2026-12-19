"""B2.4: "jump" / "spring" springt wirklich, auf dem Server an der Sprungstatistik geprueft."""
from __future__ import annotations

import re
import time

from talk import BOT, ask, prepare


def jumps(lab) -> int:
    answer = lab.rc(f"scoreboard players get {BOT} labJumps")[0]
    match = re.search(r"has (\d+)", answer)
    return int(match[1]) if match else 0


def jump(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        lab.rc("scoreboard objectives add labJumps minecraft.custom:minecraft.jump")
        before = jumps(lab)
        heard, start = len(kai.heard), time.time()
        accepted = ask(kai, sentence, "Jumped")
        done = kai.wait_for("Jumped", 30, heard)
        time.sleep(1)
        after = jumps(lab)
        return {"ok": accepted is not None and done and after > before,
                "accepted": accepted, "done": done, "jumps": after - before,
                "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"Deutsch": jump("spring"), "Englisch": jump("jump")}
