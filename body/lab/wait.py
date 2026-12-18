"""B2: „warte hier“ haelt die Stelle, auch wenn Kai weggeht oder der Bot weggeschoben wird.
„komm her“ aus 200 Bloecken: der Bot sieht Kai nicht, fragt nach Koordinaten und kommt dann."""
from __future__ import annotations

import math
import re
import time

from talk import BOT, KAI, ask, prepare

HOLD = 2      # Bloecke, so weit darf er von der Stelle weg sein
WATCH = 12    # Sekunden, so lange wird nachgesehen, ob er bleibt
FAR = 200     # B2.2: so weit steht Kai weg, weiter als der Bot sehen kann


def where(lab, who: str) -> list[float]:
    numbers = re.findall(r"(-?\d+(?:\.\d+)?)d", lab.rc(f"data get entity {who} Pos")[0])
    return [float(number) for number in numbers[:3]]


def soon(ready, seconds: float) -> float | None:
    """Sekunden, bis ready() stimmt, None: nicht in der Zeit."""
    start = time.time()
    while time.time() - start < seconds:
        if ready():
            return round(time.time() - start, 1)
        time.sleep(1)
    return None


def stays(lab, spot: list[float], seconds: float) -> bool:
    """Jede Sekunde nachsehen. Einmal zu weit weg reicht fuer rot."""
    end = time.time() + seconds
    while time.time() < end:
        if math.dist(where(lab, BOT), spot) > HOLD:
            return False
        time.sleep(1)
    return True


def kai_leaves(lab) -> dict:
    """Erst folgt er, dann wartet er. Kai geht weit weg, der Bot bleibt."""
    kai = prepare(lab)
    follows = ask(kai, "folge mir", "Mache ich")
    lab.rc(f"tp {KAI} 16 -60 10")
    near = soon(lambda: math.dist(where(lab, BOT), where(lab, KAI)) <= 4, 30)
    waits = ask(kai, "warte hier", "Mache ich")
    time.sleep(2)
    spot = where(lab, BOT)
    lab.rc(f"tp {KAI} 50 -60 30")
    held = stays(lab, spot, WATCH)
    return {"ok": follows is not None and near is not None and waits is not None and held,
            "follows": follows, "near": near, "waits": waits, "held": held, "bot": where(lab, BOT), "spot": spot}


def pushed(lab) -> dict:
    """Weggeschoben, hier mit tp. Er geht von selbst zurueck und bleibt dann dort."""
    kai = prepare(lab)
    waits = ask(kai, "warte hier", "Mache ich")
    time.sleep(2)
    spot = where(lab, BOT)
    lab.rc(f"tp {BOT} {spot[0] + 6} {spot[1]} {spot[2] + 4}")
    back = soon(lambda: math.dist(where(lab, BOT), spot) <= HOLD, 30)
    held = back is not None and stays(lab, spot, WATCH)
    return {"ok": waits is not None and held, "waits": waits, "back": back, "held": held, "bot": where(lab, BOT), "spot": spot}


def from_far(lab) -> dict:
    kai = prepare(lab, distance=FAR)
    heard, start = len(kai.heard), time.time()
    asked = ask(kai, "komm her", "Koordinaten")
    answered = ask(kai, f"{FAR} -60 0", "Mache ich")
    done = kai.wait_for("Fertig", 180, heard)
    distance = round(math.dist(where(lab, BOT), where(lab, KAI)), 1)
    return {"ok": asked is not None and answered is not None and done and distance <= 5,
            "asked": asked, "answered": answered, "done": done, "distance": distance,
            "seconds": round(time.time() - start, 1)}


WAIT = {"Kai geht weg": kai_leaves, "weggeschoben": pushed}
COME = {"aus 200 Blöcken": from_far}
