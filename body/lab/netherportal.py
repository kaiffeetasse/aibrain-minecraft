"""B10.3: Auf "bau ein netherportal" baut und entzuendet der Bot ein echtes Portal."""
from __future__ import annotations

import json
import time
import urllib.request

from talk import BOT, amount, ask, prepare
from world import API_PORT


def portal_pos(lab) -> list[int] | None:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/zustand",
                                     headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=10) as answer:
        info = json.load(answer).get("portal")
    return info.get("pos") if info else None


def build(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:obsidian 14", f"give {BOT} minecraft:flint_and_steel")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "bau ein netherportal", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(1)
    pos = portal_pos(lab)
    lit = bool(pos) and "passed" in lab.rc(
        f"execute if block {pos[0]} {pos[1]} {pos[2]} minecraft:nether_portal")[0]
    left = amount(lab, BOT, "obsidian")
    return {"ok": accepted is not None and done and lit and left == 0,
            "accepted": accepted, "done": done, "pos": pos, "lit": lit, "obsidian": left,
            "seconds": round(time.time() - start, 1)}


SCENES = {"Netherportal": build}
