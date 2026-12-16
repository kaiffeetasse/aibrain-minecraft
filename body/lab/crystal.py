"""E9.3 und E9.4: Endkristalle auf Türmen mit den Maßen aus dem End, einer offen, einer im Käfig."""
from __future__ import annotations

import time

from portal import BOT, send, where

TIMEOUT = 240         # reichlich, es geht nicht um Tempo
GROUND = -60          # hier stehen die Füße
AWAY = 45             # so weit steht der Turm vom Start weg, in z
ARROWS = 64
HEALTHY = 16          # höchstens zwei Herzen Schaden
KIT = ("diamond_pickaxe", "diamond_sword", "bow", f"arrow {ARROWS}", "cobblestone 64", "cobblestone 64",
       "water_bucket", "cooked_beef 16")
ARMOR = {"head": "iron_helmet", "chest": "iron_chestplate", "legs": "iron_leggings", "feet": "iron_boots"}


def disc(radius: int) -> list[tuple[int, int]]:
    reach = range(-radius, radius + 1)
    return [(x, z) for x in reach for z in reach if x * x + z * z <= radius * radius + 1]


def cage(top: int) -> list[tuple[int, int, int]]:
    return [(x, top + y, z) for x in range(-2, 3) for z in range(-2, 3) for y in range(4)
            if abs(x) == 2 or abs(z) == 2 or y == 3]


def tower(height: int, radius: int, caged: bool) -> list[str]:
    """Wie im Spiel: Obsidian, darauf ein Bedrock mit dem Kristall, Käfig aus Eisengittern."""
    top = GROUND + height
    blocks = [f"fill {x} {GROUND} {AWAY + z} {x} {top - 1} {AWAY + z} minecraft:obsidian" for x, z in disc(radius)]
    if caged:
        blocks += [f"fill -2 {top} {AWAY - 2} 2 {top + 3} {AWAY + 2} minecraft:iron_bars",
                   f"fill -1 {top} {AWAY - 1} 1 {top + 2} {AWAY + 1} minecraft:air"]
    return [*blocks, f"setblock 0 {top} {AWAY} minecraft:bedrock",
            f"summon minecraft:end_crystal 0.5 {top + 1} {AWAY + 0.5}"]


# Alles weg, was vom letzten Durchgang steht, auch gebaute Säulen und Löcher im Boden.
CLEAN = [f"fill -24 {low} {z} 24 {low + 14} {z + 34} minecraft:air"
         for low in range(GROUND, GROUND + 60, 15) for z in range(-20, 85, 35)] + [
    f"fill -24 {GROUND - 3} {z} 24 {GROUND - 1} {z + 34} minecraft:dirt" for z in range(-20, 85, 35)]


# Im End startet der Bot auf einer Plattform tiefer als die Insel.
HOLLOW = (f"fill -2 {GROUND - 2} -2 2 {GROUND - 1} 2 minecraft:air",)


def judge_climb(gone: bool, arrows: int, health: float, died: bool, y: float) -> dict:
    """Grün: Kristall weg, der Bot lebt, ist kaum verletzt und steht wieder auf dem Boden, nicht darin."""
    return {"ok": gone and not died and health >= HEALTHY and GROUND <= y < GROUND + 2,
            "gone": gone, "arrows": arrows, "health": health, "died": died, "y": round(y, 1)}


def judge_shot(gone: bool, arrows: int, health: float, died: bool, y: float) -> dict:
    """Grün: wie oben, und er hat dafür geschossen."""
    result = judge_climb(gone, arrows, health, died, y)
    return {**result, "ok": result["ok"] and arrows < ARROWS}


def scene(height: int, radius: int, caged: bool, judge, start_z: int = 0, setup: tuple[str, ...] = (),
          start_y: int = GROUND, kit: tuple[str, ...] = KIT):
    def play(lab) -> dict:
        send(lab, "@stop")
        lab.rc("difficulty peaceful", f"clear {BOT}", f"effect clear {BOT}", "forceload add -24 -20 24 84")
        lab.wait(lambda: "passed" in lab.rc("execute if loaded -24 0 -20 if loaded 24 0 84")[0], 60,
                 "Labor lädt nicht")
        lab.rc("kill @e[type=!player]", *CLEAN, "kill @e[type=!player]", *setup, f"tp {BOT} 0 {start_y} {start_z} 0 0",
               "gamerule naturalRegeneration false", f"effect give {BOT} minecraft:instant_health 1 10 true",
               f"effect give {BOT} minecraft:saturation 1 20 true", *(f"give {BOT} minecraft:{item}" for item in kit),
               *(f"item replace entity {BOT} armor.{slot} with minecraft:{item}" for slot, item in ARMOR.items()),
               *tower(height, radius, caged))
        # "clear" mit 0 nimmt nichts weg, es zählt nur.
        crystal = "execute if entity @e[type=minecraft:end_crystal]"
        lab.wait(lambda: "passed" in lab.rc(crystal)[0], 10, "Kristall fehlt")
        # Auf "peaceful" tut keine Explosion weh, der Test waere dann wertlos.
        lab.rc("difficulty easy")
        time.sleep(3)
        deaths, start, died, settled, result = lab.deaths(BOT), time.time(), False, False, {"ok": False}
        send(lab, "drache")
        while time.time() - start < TIMEOUT and not died and not result["ok"]:
            time.sleep(0.5)
            died = lab.deaths(BOT) > deaths
            counted = lab.rc(f"clear {BOT} minecraft:arrow 0")[0]
            arrows = next((int(word) for word in counted.split() if word.isdigit()), 0)
            result = judge("passed" not in lab.rc(crystal)[0], arrows, lab.number(BOT, "Health"), died,
                           where(lab)[1][1])
            if result["ok"] and not settled:
                # Beim Graben kommt er auch an der richtigen Hoehe vorbei. Er muss dort bleiben.
                settled, result["ok"] = True, False
                time.sleep(3)
        send(lab, "@stop")
        lab.rc("gamerule naturalRegeneration true")
        return {**result, "seconds": round(time.time() - start, 1)}
    return play


SHOOT = {"offener Turm, 30 hoch": scene(30, 3, False, judge_shot),
         "zu nah am Turm": scene(30, 3, False, judge_shot, AWAY - 12),
         "aus einer Mulde, 50 hoch": scene(50, 5, False, judge_shot, 0, HOLLOW, GROUND - 2)}
CLIMB = {"Käfig, 18 hoch": scene(18, 2, True, judge_climb),
         "aus einer Mulde": scene(18, 2, True, judge_climb, 0, HOLLOW, GROUND - 2),
         "ohne Baumaterial": scene(18, 2, True, judge_climb,
                                   kit=tuple(item for item in KIT if "cobblestone" not in item))}
