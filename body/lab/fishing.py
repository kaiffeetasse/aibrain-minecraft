"""M3.3: Auf "geh angeln" angelt der Bot im Wasser und holt einen Kabeljau."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare


def fishing(lab) -> dict:
    kai = prepare(lab)
    lab.rc("fill 4 -62 4 10 -61 10 minecraft:water", f"give {BOT} minecraft:fishing_rod")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "geh angeln", "On it")
    done = kai.wait_for("Completed", 180, heard)
    time.sleep(1)
    cod = amount(lab, BOT, "cod")
    return {"ok": accepted is not None and done and cod >= 1, "accepted": accepted, "done": done,
            "cod": cod, "seconds": round(time.time() - start, 1)}


SCENES = {"Angeln": fishing}
