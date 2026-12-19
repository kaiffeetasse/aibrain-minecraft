"""B9.3/B8.3: Inhalt einer Truhe ansehen und eine gemischte Truhe sortieren, auf dem Server geprueft."""
from __future__ import annotations

import re
import time

from talk import BOT, prepare


def items(lab, pos: tuple[int, int, int]) -> list[tuple[int, int, str]]:
    text = lab.rc(f"data get block {pos[0]} {pos[1]} {pos[2]} Items")[0]
    result = []
    for entry in re.findall(r"\{[^{}]*\}", text):
        item = re.search(r'id: "minecraft:(\w+)"', entry)
        slot = re.search(r"Slot: (-?\d+)b", entry)
        count = re.search(r"count: (\d+)", entry)
        if item and slot and count:
            result.append((int(slot[1]), int(count[1]), item[1]))
    return sorted(result)


def look(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        pos = (13, -60, -3)
        lab.rc(f"setblock {pos[0]} {pos[1]} {pos[2]} minecraft:chest[facing=north]",
               f"item replace block {pos[0]} {pos[1]} {pos[2]} container.0 with minecraft:iron_ingot 5")
        time.sleep(1)
        heard, start = len(kai.heard), time.time()
        kai.whisper(BOT, sentence)
        answered = kai.wait_for("iron_ingot", 30, heard)
        time.sleep(1)
        kept = items(lab, pos)
        return {"ok": answered and kept == [(0, 5, "iron_ingot")], "answered": answered,
                "chest": kept, "seconds": round(time.time() - start, 1)}
    return run


def sort(sentence: str):
    def run(lab) -> dict:
        kai = prepare(lab)
        pos = (14, -60, 2)
        lab.rc(f"setblock {pos[0]} {pos[1]} {pos[2]} minecraft:chest[facing=north]",
               f"item replace block {pos[0]} {pos[1]} {pos[2]} container.0 with minecraft:dirt 5",
               f"item replace block {pos[0]} {pos[1]} {pos[2]} container.4 with minecraft:dirt 5")
        time.sleep(1)
        heard, start = len(kai.heard), time.time()
        kai.whisper(BOT, sentence)
        answered = kai.wait_for("Sorted", 60, heard)
        time.sleep(1)
        kept = items(lab, pos)
        return {"ok": answered and kept == [(0, 10, "dirt")], "answered": answered,
                "chest": kept, "seconds": round(time.time() - start, 1)}
    return run


LOOK = {"Deutsch": look("was ist in der truhe?"), "Englisch": look("what is in the chest?")}
SORT = {"Deutsch": sort("sortier die truhe"), "Englisch": sort("sort the chest")}
