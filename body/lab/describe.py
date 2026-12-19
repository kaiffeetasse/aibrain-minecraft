"""B12.2: Kai beschreibt ein Haus. Das Gehirn zeigt den Plan, gebaut wird nur nach dem Ja. Der Server zaehlt die Bloecke."""
from __future__ import annotations

import json
import re
import time
import urllib.request

from build import strip
from talk import BOT, ask, prepare
from world import API_PORT

WISH = "bau ein haus für 2 personen"
SHOWN = "Should I build"
WAIT = 30  # Sekunden ohne Ja, in denen nichts passieren darf
AREA = "-20 -60 -20 20 -50 20"


def shown_plan(kai, heard: int) -> tuple[list[int], str] | None:
    """Ecke und Titel aus der Antwort, so wie Kai sie gelesen hat."""
    for line in kai.heard[heard:]:
        if SHOWN in line and (match := re.search(r"Plan: (.+?) made of .*? at (-?\d+) (-?\d+) (-?\d+)\.", line)):
            return [int(match[2]), int(match[3]), int(match[4])], match[1]
    return None


def untouched(lab) -> dict:
    """Bloecke ueber dem Gras und Loecher im Gras. Zaehlt per fill, danach ist beides wie vorher."""
    placed = lab.rc(f"fill {AREA} minecraft:air")[0]
    holes = lab.rc("fill -20 -61 -20 20 -61 20 minecraft:grass_block replace minecraft:air")[0]
    count = {name: int(match[1]) if (match := re.search(r"filled (\d+)", answer)) else 0
             for name, answer in (("placed", placed), ("holes", holes))}
    count["ok"] = count == {"placed": 0, "holes": 0}
    return count


def propose(lab):
    kai = prepare(lab)
    heard = len(kai.heard)
    answer = ask(kai, WISH, SHOWN)
    return kai, heard, answer


def no_answer(lab) -> dict:
    kai, heard, answer = propose(lab)
    time.sleep(WAIT)
    still = untouched(lab)
    return {"ok": answer is not None and still["ok"], "answer": answer, "plan": shown_plan(kai, heard), **still}


def said_no(lab) -> dict:
    kai, _, answer = propose(lab)
    no = ask(kai, "nein", "ich baue nicht")
    time.sleep(WAIT)
    late = ask(kai, "ja", "nichts vorgeschlagen")
    time.sleep(5)
    still = untouched(lab)
    return {"ok": answer is not None and no is not None and late is not None and still["ok"], "answer": answer,
            "no": no, "late_yes": late, **still}


def plan_of(lab, name: str, wood: str) -> dict:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}/plan?name={name}&holz={wood}",
                                     headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)


def then_yes(lab) -> dict:
    """Erst warten wie oben, dann ja. Gebaut sein muss genau, was gezeigt wurde, an der gezeigten Stelle."""
    kai = prepare(lab)
    plan = plan_of(lab, "for_2", "spruce")
    for item, count in {**plan["material"], "dirt": 64}.items():
        lab.rc(f"give {BOT} minecraft:{item} {count + 4}")
    time.sleep(1)
    heard = len(kai.heard)
    answer = ask(kai, WISH, SHOWN)
    shown = shown_plan(kai, heard)
    time.sleep(WAIT)
    before = untouched(lab)
    start, heard = time.time(), len(kai.heard)
    yes = ask(kai, "ja", "On it")
    done = kai.wait_for("Completed", 15 * 60, heard)
    seconds = round(time.time() - start)
    wrong, right = [], 0
    if shown:
        (x0, y0, z0), _ = shown
        for x, y, z, block in plan["bloecke"]:
            if "passed" in lab.rc(f"execute if block {x0 + x} {y0 + y} {z0 + z} {strip(block[10:])}")[0]:
                right += 1
            else:
                wrong.append(f"{x} {y} {z} {block}")
    dirt = leftover_at(lab, shown[0] if shown else [0, 0, 0], plan)
    return {"ok": bool(answer and shown and before["ok"] and yes and done and not wrong and dirt == 0),
            "shown": shown, "nothing_before_yes": before, "yes": yes, "done": done, "right": right,
            "of": len(plan["bloecke"]), "wrong": wrong[:8], "dirt": dirt, "seconds": seconds}


def leftover_at(lab, corner: list[int], plan: dict) -> int:
    """Geruest-Erde rund um das Haus, wie build.leftover, nur an der gezeigten Stelle."""
    x, y, z = corner
    answer = lab.rc(f"fill {x - 4} {y} {z - 4} {x + plan['breite'] + 4} {y + plan['hoehe'] + 4} "
                    f"{z + plan['laenge'] + 4} minecraft:air replace minecraft:dirt")[0]
    match = re.search(r"filled (\d+)", answer)
    return int(match[1]) if match else 0


SCENES = {"ohne Antwort": no_answer, "nein": said_no, "erst warten, dann ja": then_yes}
