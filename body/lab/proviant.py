"""U8.2: Bei weniger als 8 Essen auffuellen, bevor der naechste Auftrag weitergeht."""
from __future__ import annotations

import time

from talk import BOT, amount, ask, prepare

MINIMUM = 8
TIMEOUT = 90
FOOD = {"beef": 3, "cooked_beef": 8, "bread": 5, "porkchop": 3, "cooked_porkchop": 8,
        "chicken": 2, "cooked_chicken": 6, "mutton": 2, "cooked_mutton": 6, "carrot": 3,
        "baked_potato": 5, "apple": 4, "cooked_rabbit": 5, "rabbit": 3}


def food_score(lab) -> int:
    return sum(amount(lab, BOT, item) * points for item, points in FOOD.items())


def judge(accepted, done: bool, died: bool, start_food: int, first_dirt_food: int | None,
          end_food: int, dirt: int) -> dict:
    ok = (accepted is not None and done and not died and start_food < MINIMUM
          and first_dirt_food is not None and first_dirt_food >= MINIMUM
          and end_food >= MINIMUM and dirt >= 5)
    return {"ok": ok, "accepted": accepted, "done": done, "died": died, "start_food": start_food,
            "food_at_first_dirt": first_dirt_food, "end_food": end_food, "dirt": dirt}


def refill_before_digging(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"clear {BOT}", "difficulty peaceful", "kill @e[type=item]")
    for x in (6, -6):
        lab.rc(f'summon minecraft:item {x} -60 0 {{Item:{{id:"minecraft:cooked_beef",count:2}}}}')
    time.sleep(2)
    start_food = food_score(lab)
    deaths, heard, start = lab.deaths(BOT), len(kai.heard), time.time()
    accepted = ask(kai, "hol 5 Erde", "Mache ich")
    first = None
    died = done = False
    while time.time() - start < TIMEOUT:
        time.sleep(0.25)
        dirt, food = amount(lab, BOT, "dirt"), food_score(lab)
        if dirt > 0 and first is None:
            first = food
        if any("Fertig" in line for line in kai.heard[heard:]):
            done = True
            break
        if lab.deaths(BOT) > deaths:
            died = True
            break
    end_food, dirt = food_score(lab), amount(lab, BOT, "dirt")
    lab.rc("kill @e[type=item]")
    return judge(accepted, done, died, start_food, first, end_food, dirt)


SCENES = {"unter 8 auffüllen": refill_before_digging}
