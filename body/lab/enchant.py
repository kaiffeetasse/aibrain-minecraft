"""M6.4: Schwert am Zaubertisch auf Zuruf verzaubern."""
from __future__ import annotations

import re
import time

from talk import BOT, ask, prepare


def enchanted(lab) -> bool:
    data = lab.rc(f"data get entity {BOT} Inventory")[0]
    return bool(re.search(r'id: "minecraft:iron_sword"', data)) and "minecraft:enchantments" in data


def enchant(lab) -> dict:
    kai = prepare(lab)
    lab.rc("setblock 5 -60 5 minecraft:enchanting_table", f"xp set {BOT} 30 levels",
           f"give {BOT} minecraft:iron_sword", f"give {BOT} minecraft:lapis_lazuli 6")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "verzauber mein schwert", "On it")
    done = kai.wait_for("Enchanted", 60, heard)
    time.sleep(1)
    ok = enchanted(lab)
    return {"ok": accepted is not None and done is not None and ok, "accepted": accepted,
            "done": done is not None, "enchanted": ok, "seconds": round(time.time() - start, 1)}


SCENES = {"Verzaubern": enchant}
