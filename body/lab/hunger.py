"""U8.3: Auf "eat something" antwortet er ehrlich mit seinem Hunger und wirft kein Essen zu Kai."""
from __future__ import annotations

import re
import time

from talk import BOT, KAI, amount, prepare

REPLY = "I eat on my own"
PATTERN = re.compile(r"(?i)(eat|ate|full|hungry)")


def on_request(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"effect give {BOT} minecraft:hunger 10 100 true")
    time.sleep(1.5)
    heard, start = len(kai.heard), time.time()
    kai.whisper(BOT, "eat something")
    kai.wait_for(REPLY, 10, heard)
    answer = next((line for line in kai.heard[heard:] if REPLY in line), None)
    time.sleep(2)
    bot_food, kai_food = amount(lab, BOT, "cooked_beef"), amount(lab, KAI, "cooked_beef")
    return {"ok": answer is not None and bool(PATTERN.search(answer)) and bot_food >= 12 and kai_food == 0,
            "answer": answer[-200:] if answer else None, "bot_beef": bot_food, "kai_beef": kai_food,
            "seconds": round(time.time() - start, 1)}


SCENES = {"Essen auf Zuruf": on_request}
