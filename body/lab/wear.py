"""U12.5: Rüstung anziehen, Werkzeug in die Hand nehmen und Helm ablegen, jeweils auf dem Server geprüft."""
from __future__ import annotations

import re
import time

from talk import BOT, amount, ask, prepare


def worn(lab, item: str) -> bool:
    text = lab.rc(f"data get entity {BOT} Inventory")[0]
    selected = int(lab.number(BOT, "SelectedItemSlot"))
    slots = [int(slot) for slot, found in re.findall(r'Slot: (-?\d+)b, id: "minecraft:(\w+)"', text) if found == item]
    slots += [int(slot) for found, slot in re.findall(r'id: "minecraft:(\w+)"[^{}]*Slot: (-?\d+)b', text) if found == item]
    return any(slot >= 100 or slot < 0 or slot == selected for slot in slots)


def armor_on(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:iron_chestplate", f"give {BOT} minecraft:iron_boots")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "zieh deine rüstung an", "On it")
    done = kai.wait_for("Completed", 60, heard)
    ok_worn = worn(lab, "iron_chestplate")
    return {"ok": accepted is not None and done and ok_worn, "accepted": accepted, "done": done,
            "worn": ok_worn, "seconds": round(time.time() - start, 1)}


def sword_held(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:iron_sword")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "hold your sword", "On it")
    done = kai.wait_for("Completed", 60, heard)
    held = worn(lab, "iron_sword")
    return {"ok": accepted is not None and done and held, "accepted": accepted, "done": done,
            "held": held, "seconds": round(time.time() - start, 1)}


def helmet_off(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"item replace entity {BOT} armor.head with minecraft:iron_helmet")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "take off your helmet", "On it")
    done = kai.wait_for("Took off", 60, heard)
    time.sleep(1)
    still_worn = worn(lab, "iron_helmet")
    have = amount(lab, BOT, "iron_helmet")
    return {"ok": accepted is not None and done and not still_worn and have >= 1,
            "accepted": accepted, "done": done, "still_worn": still_worn, "have": have,
            "seconds": round(time.time() - start, 1)}


SCENES = {"Rüstung an": armor_on, "Schwert in der Hand": sword_held, "Helm aus": helmet_off}
