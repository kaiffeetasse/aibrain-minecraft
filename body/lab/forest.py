"""B4.2: 64 Holz liefern und nachpflanzen. Ein Birkenwald, Kai will 64 Holz. Am Ende hat Kai das Holz,
und wo ein Baum gefaellt ist, steht ein Setzling."""
from __future__ import annotations

import time

from talk import BOT, KAI, amount, ask, prepare

WOOD = 64
LIMIT = 900  # Sekunden: faellen, Setzlinge aus dem Laub holen, pflanzen, bringen
TREES = [(x, z) for z in (8, 13, 18) for x in range(-16, 17, 4)]


def is_log(lab, x: int, z: int) -> bool:
    return "passed" in lab.rc(f"execute if block {x} -60 {z} minecraft:birch_log")[0]


def is_sapling(lab, x: int, z: int) -> bool:
    return "passed" in lab.rc(f"execute if block {x} -60 {z} minecraft:birch_sapling")[0]


def clear(lab) -> None:
    lab.rc("fill -20 -60 -20 20 -50 20 minecraft:air", "fill -20 -49 -20 20 -35 20 minecraft:air", "kill @e[type=item]")


def wood(lab) -> dict:
    kai = prepare(lab)
    clear(lab)
    lab.rc(f"give {BOT} minecraft:iron_axe")
    for x, z in TREES:
        lab.rc(f"place feature minecraft:birch {x} -60 {z}")
    stumps = [(x, z) for x, z in TREES if is_log(lab, x, z)]
    try:
        heard, start = len(kai.heard), time.time()
        accepted = ask(kai, "hol mir 64 Holz", "Bäume nachpflanzen")
        done = kai.wait_for("Completed", LIMIT, heard)
        seconds = round(time.time() - start, 1)
        time.sleep(3)  # Geworfenes laesst sich erst nach 2 Sekunden aufheben
        got = amount(lab, KAI, "birch_log")
        cut = [spot for spot in stumps if not is_log(lab, *spot)]
        bare = [spot for spot in cut if not is_sapling(lab, *spot)]
    finally:
        clear(lab)  # die anderen Lagen raeumen nur bis Hoehe -55 ab, Baumkronen reichen hoeher
    return {"ok": accepted is not None and done and got >= WOOD and len(cut) > 0 and not bare,
            "accepted": accepted, "done": done, "kai_has": got, "trees": len(stumps), "cut": len(cut),
            "bare": bare, "seconds": seconds}


SCENES = {"Birkenwald": wood}
