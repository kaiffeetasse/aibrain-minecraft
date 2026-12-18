"""B20.2: Eine fremde Truhe in einem Haus bleibt zu. Der Bot fragt und oeffnet sie erst nach „ja“."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from talk import BOT, KAI, amount, ask, prepare
from world import API_PORT, LabError

CHEST = (13, -60, 3)  # neben Kai, der bei 12 -60 0 steht
WISH = "hol mir 3 Eisen aus der Truhe"
WAIT = 30  # so lange darf nichts passieren, wenn keiner ja sagt


def chest_house(lab) -> None:
    """Truhe mit 5 Eisen vor einer Bretterwand, wie in einem Haus."""
    x, y, z = CHEST
    lab.rc(f"fill {x - 1} {y} {z + 1} {x + 1} {y + 2} {z + 1} minecraft:oak_planks",
           f"setblock {x} {y} {z} minecraft:chest[facing=north]",
           f"item replace block {x} {y} {z} container.0 with minecraft:iron_ingot 5")
    release(lab, False)  # Freigaben aus frueheren Durchgaengen gelten in dieser Welt nicht


def release(lab, free: bool) -> None:
    """Der Client sieht eine eben gesetzte Truhe erst nach ein paar Ticks, bis dahin antwortet der Koerper 404."""
    x, y, z = CHEST
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/truhe",
                                     json.dumps({"x": x, "y": y, "z": z, "frei": free}).encode(),
                                     {"X-Blockmate-Token": lab.api_token, "Content-Type": "application/json"})
    for _ in range(20):
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                answer.read()
                return
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            time.sleep(0.5)
    raise LabError("Der Bot sieht die Truhe nicht")


def in_chest(lab) -> int:
    """Eisen in der Truhe, auf dem Server gezaehlt."""
    x, y, z = CHEST
    text = lab.rc(f"data get block {x} {y} {z} Items")[0]
    return sum(int(count) for count in re.findall(r'count: (\d+), (?:Slot: \d+b, )?id: "minecraft:iron_ingot"', text)) \
        + sum(int(count) for count in re.findall(r'id: "minecraft:iron_ingot", count: (\d+)', text))


def closed(lab) -> dict:
    kept, bot = in_chest(lab), amount(lab, BOT, "iron_ingot")
    return {"chest": kept, "bot": bot, "ok": kept == 5 and bot == 0}


def ask_first(lab):
    kai = prepare(lab)
    chest_house(lab)
    return kai, ask(kai, WISH, "Darf ich")


def said_no(lab) -> dict:
    kai, asked = ask_first(lab)
    time.sleep(WAIT)
    waiting = closed(lab)
    answered = ask(kai, "nein", "bleibt zu")
    time.sleep(10)
    after = closed(lab)
    return {"ok": asked is not None and waiting["ok"] and answered is not None and after["ok"],
            "asked": asked, "waiting": waiting, "no": answered, "after": after}


def said_yes(lab) -> dict:
    kai, asked = ask_first(lab)
    time.sleep(WAIT)
    waiting = closed(lab)
    heard, start = len(kai.heard), time.time()
    yes = ask(kai, "ja", "Mache ich")
    done = kai.wait_for("Fertig", 180, heard)
    time.sleep(3)  # Geworfenes laesst sich erst nach 2 Sekunden aufheben
    got, left = amount(lab, KAI, "iron_ingot"), in_chest(lab)
    return {"ok": asked is not None and waiting["ok"] and yes is not None and done and got >= 3 and left == 2,
            "asked": asked, "waiting": waiting, "yes": yes, "done": done, "kai_has": got, "chest": left,
            "seconds": round(time.time() - start, 1)}


SCENES = {"nein": said_no, "ja": said_yes}
