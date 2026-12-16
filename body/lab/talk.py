"""B15 bis B17: Kai fluestert, das Gehirn (brain/) arbeitet, gemessen wird auf dem Server."""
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


def team(lab) -> Player:
    """Gehirn und Kai, einmal je Welt. Das Labor beendet beide mit."""
    if not hasattr(lab, "kai"):
        book = lab.client / "buch.json"
        book.unlink(missing_ok=True)
        lab.brain_log = lab.client / "brain.log"
        lab._start({"command": [sys.executable, str(Path(BODY.parent / "brain/blockmate.py"))], "dir": str(lab.client)},
                   lab.brain_log, {"BODY_API_PORT": str(API_PORT), "BODY_API_TOKEN": lab.api_token,
                                   "BLOCKMATE_CHEFS": KAI, "BLOCKMATE_WEB": f"127.0.0.1:{WEB_PORT}",
                                   "BLOCKMATE_BUCH": str(book), "BLOCKMATE_MODELL": "aus"})
        lab.wait(lambda: "Blockmate: http" in lab.brain_log.read_text(), 20, "Gehirn startet nicht")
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
    ask(kai, "stopp", "Ich mache gerade nichts", 3) or ask(kai, "stopp", "Ich mache gerade nichts", 3)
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
    accepted = ask(kai, "hol mir 5 Erde", "Mache ich")
    done = kai.wait_for("Fertig", 90, heard)
    time.sleep(3)  # Geworfenes laesst sich erst nach 2 Sekunden aufheben
    got = amount(lab, KAI, "dirt")
    return {"ok": accepted is not None and done and got >= 5, "accepted": accepted, "done": done, "kai_has": got,
            "bot_has": amount(lab, BOT, "dirt"),
            "on_ground": lab.rc("execute as @e[type=item] run data get entity @s Pos")[0][:200], "seconds": round(time.time() - start, 1)}


def stop_digging(lab) -> dict:
    kai = prepare(lab)
    ask(kai, "hol 200 Erde", "Mache ich")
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


DELIVER = {"5 Erde bringen": deliver}
STOP = {"beim Graben": stop_digging}
IMPOSSIBLE = {"Spieler zu weit weg": out_of_sight}
