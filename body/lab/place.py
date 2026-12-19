"""B19.3: Fackel, Truhe und Werkbank neben dem Spieler platzieren, ohne Gebautes zu verändern."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare


def place(lab, item: str, sentence: str, setup: tuple[str, ...] = ()) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:{item}", *setup)
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, sentence, "On it")
    done = kai.wait_for("Completed", 60, heard)
    time.sleep(1)
    left = amount(lab, BOT, item)
    return {"ok": accepted is not None and done and left == 0, "accepted": accepted, "done": done,
            "left": left, "seconds": round(time.time() - start, 1)}


def torch(lab) -> dict:
    return place(lab, "torch", "stell hier eine fackel hin")


def chest(lab) -> dict:
    return place(lab, "chest", "place a chest")


def table(lab) -> dict:
    return place(lab, "crafting_table", "put down the crafting table")


def wall_intact(lab) -> dict:
    result = place(lab, "torch", "place a torch here",
                   ("fill 2 -60 -3 2 -58 3 minecraft:oak_planks",))
    kept = "passed" in lab.rc("execute if block 2 -60 0 minecraft:oak_planks")[0]
    return {**result, "ok": result["ok"] and kept, "wall": kept}


SCENES = {"Fackel": torch, "Truhe": chest, "Werkbank": table, "Wand bleibt": wall_intact}
