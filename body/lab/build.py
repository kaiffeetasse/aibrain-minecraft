"""B11.2 und B11.4: Der Bot baut einen Bauplan. Der Server vergleicht danach jeden Block und zaehlt Geruest-Erde."""
from __future__ import annotations

import json
import re
import time
import urllib.request

from world import API_PORT, BODY, LabError

BOT = "LabBot"
GROUND = -60
X0, Z0 = 20, 20
MARGIN = 4
PLANS = BODY / "src/main/resources/plans"
# stellt das Spiel selbst ein, wie in PlanSchematic.IGNORED
IGNORED = {"north", "south", "east", "west", "up", "shape", "waterlogged", "powered", "open", "distance", "persistent",
           "hinge", "age", "moisture", "power", "lit", "extended", "triggered", "delay", "locked", "conditional",
           "in_wall", "attached", "part", "rotation"}


def load(name: str, wood: str) -> dict[tuple[int, int, int], str]:
    """Zelle -> Block mit den Eigenschaften, die zaehlen. "." wird Luft, " " fehlt."""
    plan = json.loads((PLANS / f"{name}.json").read_text(encoding="utf-8"))
    cells = {}
    if "palette" in plan:
        palette = [block.replace("{holz}", wood) for block in plan["palette"]]
        for y, layer in enumerate(plan["cells"]):
            for z, row in enumerate(layer):
                for x, value in enumerate(row):
                    if value == -1:
                        continue
                    cells[(x, y, z)] = "minecraft:air" if value == -2 else strip(palette[value])
        return cells
    for y, layer in enumerate(plan["layers"]):
        for z, row in enumerate(layer):
            for x, sign in enumerate(row):
                if sign == " ":
                    continue
                block = "air" if sign == "." else plan["symbols"][sign].replace("{holz}", wood)
                cells[(x, y, z)] = strip(block)
    return cells


def strip(block: str) -> str:
    match = re.fullmatch(r"(?:minecraft:)?([a-z_]+)(?:\[(.*)\])?", block)
    props = [p for p in (match[2] or "").split(",") if p and p.split("=")[0] not in IGNORED]
    return "minecraft:" + match[1] + (f"[{','.join(props)}]" if props else "")


def materials(cells: dict) -> dict[str, int]:
    need: dict[str, int] = {}
    for block in cells.values():
        item = block[10:].split("[")[0]
        if item == "air" or (item.endswith("_door") and "half=upper" in block):
            continue
        item = {"wall_torch": "torch", "water": "water_bucket", "lava": "lava_bucket", "farmland": "dirt",
                "wheat": "wheat_seeds", "carrots": "carrot", "potatoes": "potato", "beetroots": "beetroot_seeds",
                "redstone_wire": "redstone"}.get(item, item)
        item = item.replace("_wall_sign", "_sign")
        need[item] = need.get(item, 0) + 1
        if item == "dirt" and block.startswith("minecraft:farmland"):
            need["wooden_hoe"] = 1
    return need


def order(lab, command: str) -> None:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/auftrag", method="POST",
                                     data=json.dumps({"id": f"bau-{int(time.time())}", "befehl": command}).encode(),
                                     headers={"X-Blockmate-Token": lab.api_token, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as answer:
        if answer.status != 200:
            raise LabError(f"Auftrag abgelehnt: {answer.status}")


def status(lab) -> str:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/zustand", headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)["auftrag"]["status"]


def size(cells: dict) -> tuple[int, int, int]:
    return tuple(max(cell[i] for cell in cells) + 1 for i in range(3))


def prepare(lab, cells: dict) -> None:
    w, h, l = size(cells)
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "time set day", "gamerule doDaylightCycle false",
           f"fill {X0 - 8} {GROUND} {Z0 - 8} {X0 + w + 8} {GROUND + h + 8} {Z0 + l + 8} minecraft:air",
           f"fill {X0 - 8} {GROUND - 1} {Z0 - 8} {X0 + w + 8} {GROUND - 1} {Z0 + l + 8} minecraft:grass_block",
           f"clear {BOT}", f"tp {BOT} {X0 - 3} {GROUND} {Z0 - 3}")
    time.sleep(1)
    gifts = {**{item: count + 4 for item, count in materials(cells).items()}, "dirt": 64, "cooked_beef": 16}
    for item, count in gifts.items():
        lab.rc(f"give {BOT} minecraft:{item} {count}")
    lab.rc("kill @e[type=item]")
    time.sleep(1)


def compare(lab, cells: dict) -> tuple[int, list[str]]:
    wrong = []
    for (x, y, z), block in sorted(cells.items(), key=lambda c: (c[0][1], c[0][2], c[0][0])):
        answer = lab.rc(f"execute if block {X0 + x} {GROUND + y} {Z0 + z} {block}")[0]
        if "passed" not in answer:
            wrong.append(f"{x} {y} {z} {block}")
    return len(cells) - len(wrong), wrong


def leftover(lab, cells: dict) -> int:
    """Geruest-Erde um das Haus. Zaehlt per fill, danach ist sie weg."""
    w, h, l = size(cells)
    answer = lab.rc(f"fill {X0 - MARGIN} {GROUND} {Z0 - MARGIN} {X0 + w + MARGIN} {GROUND + h + MARGIN} "
                    f"{Z0 + l + MARGIN} minecraft:air replace minecraft:dirt")[0]
    match = re.search(r"filled (\d+)", answer)
    return int(match[1]) if match else 0


def build(name: str, wood: str, minutes: float):
    def run(lab) -> dict:
        cells = load(name, wood)
        prepare(lab, cells)
        start = time.time()
        order(lab, f"build {name} {X0} {GROUND} {Z0} {wood}")
        time.sleep(2)
        state = "laeuft"
        while time.time() - start < minutes * 60 and state == "laeuft":
            time.sleep(3)
            state = status(lab)
        seconds = round(time.time() - start)
        right, wrong = compare(lab, cells)
        dirt = leftover(lab, cells)
        return {"ok": state == "fertig" and not wrong and dirt == 0, "state": state, "right": right,
                "of": len(cells), "wrong": wrong[:8], "dirt": dirt, "seconds": seconds}
    return run


HUT = {"Hut": build("hut", "oak", 10)}
HOUSE = {"Timber-framed house": build("house", "spruce", 30)}
