#!/usr/bin/env python3
"""Bewegungsprotokoll: tastet `/state` ab und schreibt jede Änderung weg.

Warum: „der Bot hat sich teleportiert" ist ohne Positionshistorie nicht prüfbar.
Der Mod selbst setzt nie eine Position (kein `setPos` im Code) — ein Sprung kann
also nur vom Server (Korrektur, Respawn), von einem Reconnect oder von einem
RCON-`tp` kommen. Dieses Protokoll macht alle drei Fälle sichtbar.

Ausgabe: `state/motion-YYYY-MM-DD.jsonl`, eine Zeile je Änderung:
  {"ts":"…","type":"move","x":…,"y":…,"z":…,"yaw":…,"path":0,"detail":"…"}
  {"ts":"…","type":"jump","from":[x,y,z],"to":[x,y,z],"delta":4.2,"detail":"…"}
  {"ts":"…","type":"lost"} / {"type":"back","pos":[x,y,z],"delta_since_lost":3.1}

Aufruf (Dienst): python3 scripts/motion_log.py --hz 2
"""
from __future__ import annotations

import argparse
import json
import math
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "..", "state")
# Ein Sprint schafft ~5,6 Blöcke/s. Alles über 9 Blöcke/s ist kein Gehen mehr,
# sondern ein gesetzter Punkt (Server-Korrektur, Respawn, Reconnect, tp).
SPEED_LIMIT = 9.0
JUMP_THRESHOLD = 3.0  # absolute Untergrenze: kleine Sätze sind Sprint, kein Teleport
ORIGIN_TOL = 0.01  # |x|<Tol und |y|<Tol und |z|<Tol = (0,0,0), also Welt lädt noch


def at_origin(pos) -> bool:
    """True, wenn /state noch den Platzhalter (0,0,0) meldet (F-031).

    Der Client liefert beim Join für ein bis zwei Abtastungen `pos=[0,0,0]`
    mit `detail="idle"`; die nächste echte Position wäre sonst ein „Sprung"
    über hunderte Blöcke.
    """
    return len(pos) == 3 and all(abs(float(v)) < ORIGIN_TOL for v in pos)


def stamp() -> str:
    return datetime.now().isoformat(timespec="milliseconds")


class Writer:
    def __init__(self) -> None:
        self.day = None
        self.handle = None

    def write(self, entry: dict) -> None:
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self.day:
            if self.handle:
                self.handle.close()
            os.makedirs(STATE, exist_ok=True)
            self.handle = open(os.path.join(STATE, f"motion-{today}.jsonl"), "a", encoding="utf-8")
            self.day = today
        entry["ts"] = stamp()
        self.handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.handle.flush()


def collect(url: str, hz: float) -> None:
    writer = Writer()
    period = 1.0 / max(0.5, hz)
    last = None
    lost_at = None
    last_emit = 0.0
    writer.write({"type": "start", "url": url, "hz": hz})
    while True:
        try:
            with urllib.request.urlopen(f"{url}/state", timeout=5) as response:
                state = json.load(response)
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as error:
            if lost_at is None:
                lost_at = time.time()
                writer.write({"type": "lost", "error": str(error)[:120]})
            time.sleep(period)
            continue

        if not state.get("inGame"):
            if lost_at is None:
                lost_at = time.time()
                writer.write({"type": "not_in_game", "detail": state.get("detail", "")[:120]})
            time.sleep(period)
            continue

        x, y, z = state["pos"]
        if at_origin((x, y, z)):
            # Kein Messwert: (0,0,0) ist der Platzhalter vor dem Weltspawn (F-031).
            if last is not None:
                writer.write({"type": "join_origin", "from": [round(v, 2) for v in last],
                              "detail": "Position (0,0,0) — Welt lädt noch, kein Sprung"})
                last = None
            time.sleep(period)
            continue
        now = time.time()
        if lost_at is not None:
            entry = {"type": "back", "pos": [round(x, 2), round(y, 2), round(z, 2)],
                     "away_s": round(now - lost_at, 2)}
            if last:
                moved = math.dist((x, y, z), last)
                entry["delta_since_lost"] = round(moved, 2)
                if moved > JUMP_THRESHOLD:
                    entry["note"] = "Position nach Unterbrechung gesprungen — Reconnect oder Korrektur"
            writer.write(entry)
            lost_at = None
            last = (x, y, z)
            last_emit = now
            time.sleep(period)
            continue

        if last:
            moved = math.dist((x, y, z), last)
            dt = max(1e-3, now - last_emit)
            speed = moved / dt
            if moved > JUMP_THRESHOLD or speed > SPEED_LIMIT:
                writer.write({
                    "type": "jump",
                    "from": [round(v, 2) for v in last],
                    "to": [round(x, 2), round(y, 2), round(z, 2)],
                    "delta": round(moved, 2),
                    "dt_ms": int(dt * 1000),
                    "speed": round(speed, 1),
                    "path": state.get("path"),
                    "detail": state.get("detail", "")[:140],
                })
        # Regelmäßig eine Zeile, damit man den Weg nachvollziehen kann (~2/s).
        if now - last_emit >= 0.5 or (last and math.dist((x, y, z), last) > 0.15):
            writer.write({
                "type": "move",
                "x": round(x, 2), "y": round(y, 2), "z": round(z, 2),
                "yaw": round(state.get("yaw", 0), 1),
                "path": state.get("path"),
                "detail": state.get("detail", "")[:140],
            })
            last_emit = now
        last = (x, y, z)
        time.sleep(period)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bewegungsprotokoll des Client-Agenten")
    parser.add_argument("--url", default="http://127.0.0.1:18799")
    parser.add_argument("--hz", type=float, default=2.0)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    collect(args.url, args.hz)
    return 0


if __name__ == "__main__":
    sys.exit(main())
