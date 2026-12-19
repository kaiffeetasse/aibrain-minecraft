"""B20.3: Sieht der Bot den Empfaenger nicht, legt er die Sachen in eine eigene Truhe und sagt, wo sie steht.
Die naechste Lieferung kommt in dieselbe Truhe. Eine fremde daneben bleibt leer."""
from __future__ import annotations

import re
import time

from talk import BOT, KAI, amount, ask, prepare

FAR = 900                # so weit sieht der Bot Kai nicht
FOREIGN = (9, -60, 9)    # steht schon da, gehoert nicht dem Bot
WHERE = re.compile(r"in the chest at (-?\d+) (-?\d+) (-?\d+)")


def content(lab, pos: tuple[int, ...], item: str) -> int:
    """Stueck in der Truhe, auf dem Server gezaehlt. -1: dort steht keine."""
    text = lab.rc(f"data get block {' '.join(map(str, pos))} Items")[0]
    if "block data" not in text:
        return -1 if "not a block entity" in text else 0
    return sum(int(found[0] or found[1]) for found in re.findall(
        rf'count: (\d+), (?:Slot: \d+b, )?id: "minecraft:{item}"|id: "minecraft:{item}", count: (\d+)', text))


def told(kai, heard: int, seconds: float) -> tuple[int, ...] | None:
    """Die Stelle aus seiner Nachricht, None: er hat keine gesagt."""
    if not kai.wait_for("in the chest at", seconds, heard):
        return None
    return next(tuple(map(int, match.groups())) for line in kai.heard[heard:] if (match := WHERE.search(line)))


def away(lab):
    kai = prepare(lab, distance=FAR)
    x, y, z = FOREIGN
    lab.rc(f"setblock {x} {y} {z} minecraft:chest", f"give {BOT} minecraft:oak_log 4")
    time.sleep(1)
    return kai


def new_then_known(lab) -> dict:
    """Zwei Lieferungen. Fuer die erste baut er eine Truhe, die zweite kommt dazu."""
    kai = away(lab)
    start, spots = time.time(), []
    for _ in range(2):
        heard = len(kai.heard)
        ask(kai, "hol mir 5 Erde", "On it")
        spots.append(told(kai, heard, 150))
    stored = content(lab, spots[0], "dirt") if spots[0] else -1
    foreign = content(lab, FOREIGN, "dirt")
    return {"ok": spots[0] is not None and spots[0] == spots[1] and spots[0] != FOREIGN and stored == 10 and foreign == 0,
            "spots": spots, "stored": stored, "foreign": foreign, "bot": amount(lab, BOT, "dirt"),
            "seconds": round(time.time() - start, 1)}


def wood(lab) -> dict:
    """Fuer die Truhe braucht er selbst Holz. Trotzdem liegen am Ende alle fuenf Staemme darin."""
    kai = prepare(lab, distance=FAR)
    lab.rc("fill 6 -60 -6 6 -57 -4 minecraft:oak_log")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    ask(kai, "hol mir 5 Holz", "On it")
    spot = told(kai, heard, 240)
    stored = content(lab, spot, "oak_log") if spot else -1
    return {"ok": stored == 5, "spot": spot, "stored": stored, "seconds": round(time.time() - start, 1)}


def on_request(lab) -> dict:
    """ "leg deine Erde in die Truhe", und Kai steht daneben."""
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:dirt 7", f"give {BOT} minecraft:oak_log 4")
    time.sleep(1)
    heard = len(kai.heard)
    ask(kai, "leg deine Erde in die Truhe", "On it")
    spot = told(kai, heard, 120)
    stored = content(lab, spot, "dirt") if spot else -1
    return {"ok": stored == 7 and amount(lab, KAI, "dirt") == 0, "spot": spot, "stored": stored}


SCENES = {"neue, dann bekannte Truhe": new_then_known, "Holz": wood, "auf Wunsch": on_request}
