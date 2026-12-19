"""B15 bis B18: Kai fluestert, das Gehirn (brain/) arbeitet, gemessen wird auf dem Server."""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

from kai import Player
from world import API_PORT, BODY, PORT, LabError

BOT, KAI = "LabBot", "Kai"
WEB_PORT = 25574
FAST = 2.0  # Sekunden, so schnell muss eine Antwort da sein


def start_brain(lab) -> None:
    lab.brain_log = lab.client / "brain.log"
    env = {"BODY_API_PORT": str(API_PORT), "BODY_API_TOKEN": lab.api_token,
           "BLOCKMATE_OWNERS": KAI, "BLOCKMATE_WEB": f"127.0.0.1:{WEB_PORT}",
           "BLOCKMATE_BOOK": str(lab.client / "book.json"),
           "BLOCKMATE_CACHE": str(lab.client / "cache"),
           "BLOCKMATE_MODEL": "" if getattr(lab, "model", False) else "off"}
    if getattr(lab, "agent", ""):
        env["BLOCKMATE_AGENT"] = str(lab.agent)
        env["BLOCKMATE_AGENT_TIMEOUT"] = str(getattr(lab, "agent_timeout", 60))
    if getattr(lab, "agent_budget", ""):
        env["BLOCKMATE_BUDGET_USD"] = str(lab.agent_budget)
    lab._start({"command": [sys.executable, str(Path(BODY.parent / "brain/blockmate.py"))], "dir": str(lab.client)},
               lab.brain_log, env)
    lab.brain = lab.started[-1]
    lab.wait(lambda: "Blockmate: http" in lab.brain_log.read_text(), 20, "Gehirn startet nicht")


def restart_brain(lab) -> None:
    lab.started.remove(lab.brain)
    lab.brain.terminate()
    lab.brain.wait(20)
    start_brain(lab)
    time.sleep(2)


def team(lab) -> Player:
    """Gehirn und Kai, einmal je Welt. Das Labor beendet beide mit."""
    if not hasattr(lab, "kai"):
        (lab.client / "book.json").unlink(missing_ok=True)
        (lab.client / "buch.json").unlink(missing_ok=True)
        start_brain(lab)
        lab.kai = Player(KAI, PORT)
        time.sleep(2)  # das Gehirn ueberspringt, was vor seinem ersten Blick gesagt wurde
    if lab.kai.problem:
        raise LabError(f"Kai ist weg: {lab.kai.problem}")
    return lab.kai


def ask(kai: Player, sentence: str, answer: str, seconds: float = 10) -> float | None:
    """Sekunden bis zur passenden Antwort, None: keine."""
    heard, start = len(kai.heard), time.time()
    kai.whisper(BOT, sentence)
    return round(time.time() - start, 2) if kai.wait_for(answer, seconds, heard) else None


def prepare(lab, distance: int = 12) -> Player:
    kai = team(lab)
    ask(kai, "stopp", "I am not doing anything", 3) or ask(kai, "stopp", "I am not doing anything", 3)
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "time set day", f"clear {BOT}", f"clear {KAI}",
           f"gamemode survival {KAI}", f"tp {BOT} 0 -60 0 0 0", f"tp {KAI} {distance} -60 0 90 0",
           "fill -20 -61 -20 20 -61 20 minecraft:grass_block", "fill -20 -63 -20 20 -62 20 minecraft:dirt",
           "fill -20 -60 -20 20 -55 20 minecraft:air", f"give {BOT} minecraft:iron_shovel",
           f"give {BOT} minecraft:cooked_beef 16")
    time.sleep(2)
    return kai


def amount(lab, player: str, item: str) -> int:
    """Zaehlt auf dem Server, "clear ... 0" nimmt nichts weg."""
    match = re.search(r"Found (\d+)", lab.rc(f"clear {player} minecraft:{item} 0")[0])
    return int(match[1]) if match else 0


def place(lab) -> str:
    return lab.rc(f"data get entity {BOT} Pos")[0]


def deliver(lab) -> dict:
    kai = prepare(lab)
    heard, start = len(kai.heard), time.time()
    accepted = ask(kai, "hol mir 5 Erde", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(3)  # Geworfenes laesst sich erst nach 2 Sekunden aufheben
    got = amount(lab, KAI, "dirt")
    return {"ok": accepted is not None and done and got >= 5, "accepted": accepted, "done": done, "kai_has": got,
            "bot_has": amount(lab, BOT, "dirt"),
            "on_ground": lab.rc("execute as @e[type=item] run data get entity @s Pos")[0][:200], "seconds": round(time.time() - start, 1)}


def stop_digging(lab) -> dict:
    kai = prepare(lab)
    ask(kai, "hol 200 Erde", "On it")
    lab.wait(lambda: amount(lab, BOT, "dirt") >= 3, 60, "Der Bot graebt nicht")
    doing = ask(kai, "was machst du?", "200 Erde holen", FAST)
    stopped = ask(kai, "stopp", "Gestoppt", FAST)
    time.sleep(FAST)
    before = amount(lab, BOT, "dirt"), place(lab)
    time.sleep(5)
    still = (amount(lab, BOT, "dirt"), place(lab)) == before
    return {"ok": doing is not None and stopped is not None and still, "status": doing, "stopp": stopped, "still": still}


def out_of_sight(lab) -> dict:
    kai = prepare(lab, distance=900)
    answer = ask(kai, "komm her", "Nicht geschafft: Ich sehe dich nicht")
    return {"ok": answer is not None, "answer": answer}


def whole_set(lab) -> dict:
    """Material hat er dabei. Geprueft wird, dass aus einem Satz neun Teile werden und alle bei Kai ankommen."""
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:iron_ingot 40", f"give {BOT} minecraft:stick 16", f"give {BOT} minecraft:crafting_table")
    heard, start = len(kai.heard), time.time()
    ask(kai, "hol mir full eisen rüstung und werkzeuge", "On it")
    done = kai.wait_for("Completed", 300, heard)
    time.sleep(3)
    got = {part: amount(lab, KAI, f"iron_{part}") for part in
           ("helmet", "chestplate", "leggings", "boots", "pickaxe", "axe", "shovel", "sword", "hoe")}
    return {"ok": done and all(number == 1 for number in got.values()), "done": done, "kai_has": got,
            "seconds": round(time.time() - start, 1)}


def chain(lab) -> dict:
    kai = prepare(lab)
    heard, north = len(kai.heard), 0.0
    ask(kai, "hol 3 erde, dann geh 10 blöcke nach norden und komm dann her", "On it")
    end = time.time() + 90
    while time.time() < end and not kai.wait_for("Completed", 0.2, heard):
        north = min(north, lab.number(BOT, "Pos[2]"))
    distance = abs(lab.number(BOT, "Pos[0]") - 12) + abs(lab.number(BOT, "Pos[2]"))
    dirt = amount(lab, BOT, "dirt")
    return {"ok": dirt >= 3 and north < -6 and distance <= 8, "dirt": dirt, "north": north, "distance": round(distance, 1)}


def everything(lab) -> dict:
    kai = prepare(lab)
    lab.rc(f"give {BOT} minecraft:iron_ingot 3")
    time.sleep(1)
    heard = len(kai.heard)
    ask(kai, "gib mir alles was du hast", "On it")
    done = kai.wait_for("Completed", 90, heard)
    time.sleep(3)
    got = {item: amount(lab, KAI, item) for item in ("iron_ingot", "iron_shovel", "cooked_beef")}
    return {"ok": done and got == {"iron_ingot": 3, "iron_shovel": 1, "cooked_beef": 16}, "done": done, "kai_has": got}


def home(lab) -> dict:
    kai = prepare(lab)
    saved = ask(kai, "merk dir das als zuhause", "Gemerkt")
    restart_brain(lab)
    lab.rc(f"tp {BOT} -15 -60 8", f"tp {KAI} 0 -60 -15")
    time.sleep(2)
    heard = len(kai.heard)
    ask(kai, "geh nach hause", "On it")
    done = kai.wait_for("Completed", 60, heard)
    distance = abs(lab.number(BOT, "Pos[0]") - 12) + abs(lab.number(BOT, "Pos[2]"))
    return {"ok": saved is not None and done and distance <= 5, "saved": saved, "done": done, "distance": round(distance, 1)}


WILD = {"Eisenset": whole_set, "drei Dinge in einem Satz": chain, "gib mir alles": everything}
HOME = {"nach Neustart nach Hause": home}
DELIVER = {"5 Erde bringen": deliver}
STOP = {"beim Graben": stop_digging}
IMPOSSIBLE = {"Spieler zu weit weg": out_of_sight}
