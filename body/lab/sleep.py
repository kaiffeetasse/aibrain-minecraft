"""U9.3: Auf "geh schlafen" bzw. "schlaf in dem bett" liegt der Bot auf dem Server im Bett."""
from __future__ import annotations

import time

from talk import BOT, ask, prepare


def asleep(lab) -> bool:
    return "has the following" in lab.rc(f"data get entity {BOT} SleepingX")[0]


def own_bed(lab) -> dict:
    kai = prepare(lab)
    lab.rc("time set midnight", f"give {BOT} minecraft:white_bed")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "geh schlafen", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(1)
    lying = asleep(lab)
    return {"ok": accepted is not None and done and lying, "accepted": accepted, "done": done,
            "asleep": lying, "seconds": round(time.time() - start, 1)}


def nearby_bed(lab) -> dict:
    kai = prepare(lab)
    lab.rc("time set midnight",
           "setblock 5 -60 5 minecraft:red_bed[part=foot,facing=south]",
           "setblock 5 -60 6 minecraft:red_bed[part=head,facing=south]")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "schlaf in dem bett", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(1)
    lying = asleep(lab)
    return {"ok": accepted is not None and done and lying, "accepted": accepted, "done": done,
            "asleep": lying, "seconds": round(time.time() - start, 1)}


SCENES = {"eigenes Bett": own_bed, "Bett daneben": nearby_bed}
