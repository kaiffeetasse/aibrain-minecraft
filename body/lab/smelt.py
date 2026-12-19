"""E2.4: Der Bot schmelzt aus Holz Holzkohle, auch wenn keine Kohle im Inventar ist."""
from __future__ import annotations

import time

from talk import BOT, KAI, amount, ask, prepare


def charcoal(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:oak_log 6", f"give {BOT} minecraft:furnace",
           f"give {BOT} minecraft:oak_planks 8")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "hol mir 2 holzkohle", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(3)
    got = amount(lab, KAI, "charcoal")
    return {"ok": accepted is not None and done and got >= 2,
            "accepted": accepted, "done": done, "kai_has": got, "seconds": round(time.time() - start, 1)}


SCENES = {"Holzkohle mit Holz": charcoal}
