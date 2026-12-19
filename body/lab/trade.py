"""M5.4: Mit dem Dorfbewohner handeln auf Zuruf."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare

VILLAGER = ('summon minecraft:villager 5 -60 5 {NoAI:1b,VillagerData:{profession:"minecraft:farmer",level:1,'
            'type:"minecraft:plains"},Offers:{Recipes:[{buy:{id:"minecraft:wheat",count:20},'
            'sell:{id:"minecraft:emerald",count:1},maxUses:16}]}}')


def trade(lab) -> dict:
    kai = prepare(lab)
    lab.rc(VILLAGER, f"give {BOT} minecraft:wheat 20")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "handel mit dem dorfbewohner", "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    emeralds = amount(lab, BOT, "emerald")
    return {"ok": accepted is not None and done and emeralds >= 1, "accepted": accepted, "done": done,
            "emerald": emeralds, "seconds": round(time.time() - start, 1)}


SCENES = {"Handeln": trade}
