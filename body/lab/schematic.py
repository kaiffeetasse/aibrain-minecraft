"""B22.2: imported palette plans (two-storey house and farm) are built and every block is checked."""
from __future__ import annotations

import build

HOUSE = {"imported two-storey house": build.build("imported_house", "oak", 20)}
FARM = {"imported farm": build.build("imported_farm", "oak", 10)}
SCENES = {**HOUSE, **FARM}


def chat_web_plan(lab) -> dict:
    """Build a curated plan downloaded from Abfielder through the real chat, preview and yes flow."""
    import re
    import time
    from build import strip
    from describe import leftover_at, plan_of
    from talk import BOT, ask, prepare
    kai = prepare(lab)
    plan = plan_of(lab, "web_tiny_starter_home", "oak")
    for item, count in {**plan["material"], "dirt": 64}.items():
        lab.rc(f"give {BOT} minecraft:{item} {count + 4}")
    time.sleep(1)
    heard = len(kai.heard)
    answer = ask(kai, "build tiny starter home", "Should I build it", 30)
    shown = None
    for line in kai.heard[heard:]:
        match = re.search(r"Plan: (.+?) made of .*? at (-?\d+) (-?\d+) (-?\d+)\.", line)
        if match:
            shown = ([int(match[2]), int(match[3]), int(match[4])], match[1])
    heard_yes = len(kai.heard)
    yes = ask(kai, "yes", "On it", 10)
    done = kai.wait_for("Completed", 8 * 60, heard_yes)
    wrong, right = [], 0
    if shown:
        (x0, y0, z0), _ = shown
        for x, y, z, block in plan["bloecke"]:
            if "passed" in lab.rc(f"execute if block {x0 + x} {y0 + y} {z0 + z} {strip(block[10:])}")[0]:
                right += 1
            else:
                wrong.append(f"{x} {y} {z} {block}")
    dirt = leftover_at(lab, shown[0] if shown else [0, 0, 0], plan)
    return {"ok": bool(answer is not None and shown is not None and yes is not None and done
                       and not wrong and dirt == 0), "shown": shown,
            "yes": yes, "done": done, "right": right, "of": len(plan["bloecke"]), "wrong": wrong[:8],
            "dirt": dirt}


CHAT = {"curated web plan via chat": chat_web_plan}
