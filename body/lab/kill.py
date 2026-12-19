"""U3.3: Auf Zuruf Tiere toeten; Spieler, gezähmte und benannte Tiere bleiben unangetastet."""
from __future__ import annotations

import re
import time

from talk import BOT, ask, prepare


def count(lab, mob: str) -> int:
    answer = lab.rc(f"execute if entity @e[type=minecraft:{mob}]")[0]
    match = re.search(r"[Cc]ount: (\d+)", answer)
    return int(match[1]) if match else 0


def two_cows(lab) -> dict:
    kai = prepare(lab)
    lab.rc("summon minecraft:cow 4 -60 6", "summon minecraft:cow 6 -60 6",
           f"give {BOT} minecraft:iron_sword")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "töte 2 kühe", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    left = count(lab, "cow")
    return {"ok": accepted is not None and done and left == 0, "accepted": accepted, "done": done,
            "left": left, "seconds": round(time.time() - start, 1)}


def named_spared(lab) -> dict:
    kai = prepare(lab)
    lab.rc('summon minecraft:cow 4 -60 6 {CustomName:\'"Bessie"\',CustomNameVisible:1b,PersistenceRequired:1b}',
           "summon minecraft:cow 6 -60 6", f"give {BOT} minecraft:iron_sword")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "kill the cow", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    left = count(lab, "cow")
    bessie = "passed" in lab.rc("execute if entity @e[type=minecraft:cow,name=Bessie]")[0]
    return {"ok": accepted is not None and done and left == 1 and bessie,
            "accepted": accepted, "done": done, "left": left, "bessie": bessie,
            "seconds": round(time.time() - start, 1)}


SCENES = {"zwei Kühe": two_cows, "Benannte bleibt": named_spared}
