"""M8.4: Einen Heiltrank am Braustand auf Zuruf brauen."""
from __future__ import annotations

import re
import time

from talk import BOT, ask, prepare


def healing(lab) -> int:
    data = lab.rc(f"data get entity {BOT} Inventory")[0]
    return len(re.findall(r'minecraft:healing', data))


def brew(lab) -> dict:
    kai = prepare(lab)
    lab.rc("setblock 5 -60 5 minecraft:brewing_stand",
           'give LabBot minecraft:potion[potion_contents={potion:"minecraft:water"}] 3',
           f"give {BOT} minecraft:nether_wart 1",
           f"give {BOT} minecraft:glistering_melon_slice 1",
           f"give {BOT} minecraft:blaze_powder 1")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "brau einen heiltrank", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(1)
    ok = healing(lab) >= 1
    return {"ok": accepted is not None and done and ok, "accepted": accepted, "done": done,
            "healing": ok, "seconds": round(time.time() - start, 1)}


SCENES = {"Brauen": brew}
