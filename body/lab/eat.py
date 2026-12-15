"""U1.2: unter Beschuss essen, ohne dass der Schild einen Bissen abbricht."""
from __future__ import annotations

import re
import time

BOT = "LabBot"
TIMEOUT = 45
ARCHER = ('summon minecraft:{mob} {at} {{PersistenceRequired:1b,HandItems:[{{id:"minecraft:bow",count:1}},{{}}],'
          'ArmorItems:[{{}},{{}},{{}},{{id:"minecraft:iron_helmet",count:1}}]}}')
ONE = [ARCHER.format(mob="skeleton", at="~ ~ ~9")]
TWO = ONE + [ARCHER.format(mob="stray", at="~7 ~ ~-6")]


def judge(lines: list[str], died: bool) -> dict:
    ticks = [(m[1] == "true", int(m[2]), m[3] == "true") for m in
             (re.search(r"\[eat\].* biting=(\w+) left=(\d+) shielding=(\w+)", line) for line in lines) if m]
    bites = by_shield = other = 0
    before = (False, 0, False)
    for now in ticks:
        if now[0] and not before[0]:
            bites += 1
        if before[0] and not now[0] and before[1] > 2:  # der Bissen war noch nicht fertig
            if now[2]:
                by_shield += 1
            else:
                other += 1
        before = now
    return {"ok": bites > 0 and by_shield == 0 and not died,
            "bites": bites, "by_shield": by_shield, "other": other, "died": died}


def prepare(lab) -> None:
    """Gesund, 15 von 20 Hunger, 7 von 20 Leben: ab hier will der Bot essen."""
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "time set 18000", f"clear {BOT}", f"tp {BOT} 0 -60 0 0 0")
    time.sleep(1)
    lab.rc(f"effect clear {BOT}", f"effect give {BOT} minecraft:instant_health 1 10 true",
           f"effect give {BOT} minecraft:saturation 1 20 true")
    time.sleep(1.5)
    lab.rc("difficulty easy", f"item replace entity {BOT} weapon.offhand with minecraft:shield",
           f"give {BOT} minecraft:stone_sword", f"give {BOT} minecraft:dirt 32",
           "gamerule naturalRegeneration false", f"effect give {BOT} minecraft:hunger 60 250 true")
    lab.wait(lambda: lab.number(BOT, "foodLevel") <= 15, 30, "Hunger sinkt nicht")
    lab.rc(f"effect clear {BOT}", f"damage {BOT} 13 minecraft:generic")
    time.sleep(0.8)
    lab.rc("gamerule naturalRegeneration true")


def under_fire(archers: list[str]):
    def run(lab) -> dict:
        prepare(lab)
        deaths, mark = lab.deaths(BOT), lab.mark()
        lab.rc(*(f"execute at {BOT} run {archer}" for archer in archers), f"give {BOT} minecraft:cooked_rabbit 3")
        start = time.time()
        died = False
        while time.time() - start < TIMEOUT and not died and lab.number(BOT, "foodLevel") < 20:
            time.sleep(0.3)
            died = lab.deaths(BOT) > deaths
        result = judge(lab.lines(mark), died)
        if died:
            lab.wait(lambda: lab.number(BOT, "Health") > 0, 20, "Bot erscheint nach dem Tod nicht wieder")
        return {**result, "seconds": round(time.time() - start, 1)}
    return run


SCENES = {"1 Schütze": under_fire(ONE), "2 Schützen": under_fire(TWO)}
