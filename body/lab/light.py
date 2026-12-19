"""B14.2: Dunkle Stellen finden und beleuchten. Der Bot zaehlt im Dunkeln Fackeln auf die Flaeche.

Der Plan (welche Stellen, moeglichst wenige) ist B14.1 (Torches.java). Hier zaehlt der Server: stehen die
Fackeln danach wirklich an den Stellen, und ist jedes Feld rundherum hell?"
"""
from __future__ import annotations

import json
import time
import urllib.request

from world import API_PORT, LabError

BOT = "LabBot"
GROUND = -60
RADIUS = 16
AREA = RADIUS + 13  # so weit duerfen Fackeln vor der Flaeche stehen (B14.1: REACH)
MAX = 180  # so lange darf der Bot brauchen (Sekunden)

REACH = 13
TILE = REACH * REACH + (REACH + 1) * (REACH + 1)


def distance(width: int, depth: int, x: int, z: int) -> int:
    dx = max(0, max(-x, x - (width - 1)))
    dz = max(0, max(-z, z - (depth - 1)))
    return dx + dz


def tiling(width: int, depth: int, residue: int) -> list[tuple[int, int]]:
    spots = []
    for x in range(-REACH, width + REACH):
        for z in range(-REACH, depth + REACH):
            if (REACH * x + (REACH + 1) * z) % TILE != residue:
                continue
            if distance(width, depth, x, z) <= REACH:
                spots.append((x, z))
    return spots


def cover(cover_: list[list[int]], tx: int, tz: int, by: int) -> None:
    width, depth = len(cover_), len(cover_[0])
    for x in range(max(0, tx - REACH), min(width, tx + REACH + 1)):
        rest = REACH - abs(x - tx)
        for z in range(max(0, tz - rest), min(depth - 1, tz + rest) + 1):
            cover_[x][z] += by


def needed(cover_: list[list[int]], tx: int, tz: int) -> bool:
    width, depth = len(cover_), len(cover_[0])
    for x in range(max(0, tx - REACH), min(width, tx + REACH + 1)):
        rest = REACH - abs(x - tx)
        for z in range(max(0, tz - rest), min(depth - 1, tz + rest) + 1):
            if cover_[x][z] <= 1:
                return True
    return False


def light(spots: list[tuple[int, int]], x: int, z: int) -> int:
    best = 0
    for tx, tz in spots:
        there = 14 - (abs(tx - x) + abs(tz - z))
        if there > best:
            best = there
    return best


def place(width: int, depth: int) -> list[tuple[int, int]]:
    """Dasselbe wie Torches.place in Java (B14.1): Fackelstellen fuer eine Flaeche."""
    best = None
    best_outside = 1 << 30
    best_darkest = 0
    for residue in range(TILE):
        spots = tiling(width, depth, residue)
        if not spots:
            continue
        cover_ = [[0] * depth for _ in range(width)]
        for tx, tz in spots:
            cover(cover_, tx, tz, 1)
        keep = []
        for tx, tz in spots:
            if needed(cover_, tx, tz):
                keep.append((tx, tz))
            else:
                cover(cover_, tx, tz, -1)
        if any(cover_[x][z] == 0 for x in range(width) for z in range(depth)):
            continue
        outside = sum(1 for tx, tz in keep if tx < 0 or tx >= width or tz < 0 or tz >= depth)
        darkest = min(light(keep, x, z) for x in range(width) for z in range(depth))
        if best is None or len(keep) < len(best) or (len(keep) == len(best) and (
                outside < best_outside or (outside == best_outside and darkest > best_darkest))):
            best, best_outside, best_darkest = keep, outside, darkest
    return best or []


def order(lab, command: str) -> None:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/auftrag", method="POST",
                                     data=json.dumps({"id": f"licht-{int(time.time())}", "befehl": command}).encode(),
                                     headers={"X-Blockmate-Token": lab.api_token, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as answer:
        if answer.status != 200:
            raise LabError(f"Auftrag abgelehnt: {answer.status}")


def status(lab) -> str:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/zustand", headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)["auftrag"]["status"]


def prepare(lab) -> None:
    """Nacht, flache Wiese, dunkel (Blocklicht 0), 64 Fackeln im Inventar."""
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "time set 18000", "gamerule doDaylightCycle false",
           f"fill {-AREA} {GROUND - 1} {-AREA} {AREA} {GROUND - 1} {AREA} minecraft:grass_block",
           f"fill {-AREA} {GROUND} {-AREA} {AREA} {GROUND + 4} {AREA} minecraft:air",
           f"clear {BOT}", f"tp {BOT} 0 {GROUND} 0 0 0")
    time.sleep(1)
    lab.rc(f"give {BOT} minecraft:torch 64", f"give {BOT} minecraft:cooked_beef 16", "kill @e[type=item]")
    time.sleep(1)


def torch_cells(radius: int) -> list[tuple[int, int, int]]:
    width = 2 * radius + 1
    return [(spot[0] - radius, GROUND, spot[1] - radius) for spot in place(width, width)]


def dark_area(lab) -> dict:
    prepare(lab)
    cells = torch_cells(RADIUS)
    if not cells:
        return {"ok": False, "detail": "kein Fackelplan"}
    start = time.time()
    order(lab, f"light {RADIUS}")
    time.sleep(1)
    state = status(lab)
    while time.time() - start < MAX and state == "laeuft":
        time.sleep(1)
        state = status(lab)
    seconds = round(time.time() - start)
    missing = [f"{x} {y} {z}" for x, y, z in cells
               if "passed" not in lab.rc(f"execute if block {x} {y} {z} minecraft:torch")[0]]
    # Ueberdeckung: jedes Feld der Flaeche hat Blocklicht >= 1 (aus den Fackelstellen gerechnet)
    spots = [(x, z) for x, _, z in cells]
    dark = [(x, z) for x in range(-RADIUS, RADIUS + 1) for z in range(-RADIUS, RADIUS + 1)
            if light(spots, x, z) < 1]
    return {"ok": state == "fertig" and not missing and not dark, "state": state, "torches": len(cells),
            "missing": missing[:6], "dark": len(dark), "seconds": seconds}


SCENES = {"dunkle Wiese": dark_area}
