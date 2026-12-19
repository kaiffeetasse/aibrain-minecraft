"""B12.3: Mauer und Bruecke auf Zuruf, jeder Block auf dem Server geprueft."""
from __future__ import annotations

import json
import time
import urllib.request

from talk import BOT, ask, prepare
from world import API_PORT


def built(lab) -> dict | None:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/zustand",
                                     headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer).get("gebaut")


def wall(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:cobblestone 10")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "bau eine mauer 5 lang und 2 hoch", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(1)
    info = built(lab) or {}
    blocks = info.get("blocks") or []
    right = sum("passed" in lab.rc(f"execute if block {x} {y} {z} minecraft:cobblestone")[0]
                for x, y, z in blocks)
    return {"ok": accepted is not None and done and info.get("art") == "wall" and len(blocks) >= 10 and right == len(blocks),
            "accepted": accepted, "done": done, "count": len(blocks), "right": right,
            "seconds": round(time.time() - start, 1)}


def bridge(lab) -> dict:
    kai = prepare(lab)
    lab.rc("fill 4 -61 -20 7 -61 20 minecraft:water", f"give {BOT} minecraft:oak_planks 32")
    time.sleep(1)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "build a bridge over the water", "On it")
    done = kai.wait_for("Completed", 120, heard)
    time.sleep(1)
    info = built(lab) or {}
    blocks = info.get("blocks") or []
    right = sum("passed" in lab.rc(f"execute if block {x} {y} {z} minecraft:oak_planks")[0]
                for x, y, z in blocks)
    row = sum(1 for x, y, z in blocks if x in (4, 5, 6, 7) and z == 0)
    return {"ok": accepted is not None and done and info.get("art") == "bridge" and len(blocks) >= 4
                  and right == len(blocks) and row >= 4,
            "accepted": accepted, "done": done, "count": len(blocks), "right": right, "row": row,
            "seconds": round(time.time() - start, 1)}


SCENES = {"Mauer": wall, "Bruecke": bridge}
