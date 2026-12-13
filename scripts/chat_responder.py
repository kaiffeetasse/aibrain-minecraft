#!/usr/bin/env python3
"""chat_responder — antwortet im Minecraft-Chat. Ohne LLM, ausser bei Unklarheit.

Liest /chat/inbox, ignoriert eigene Zeilen, antwortet auf Ansprache und einfache
Fragen deterministisch. Nur wenn keine Regel greift, fragt es den Decision-Classifier
(kostenlos), der eine der vorgegebenen Antwortarten waehlt.
"""

from __future__ import annotations

import json
import os
import re
import signal
import sys
import time
import urllib.parse
import urllib.request

BASE = os.environ.get("CONNECTOR_URL", "http://127.0.0.1:18799")
STATE = "/tmp/chat_responder_state.json"
NAME = os.environ.get("BOT_NAME", "SuperAnii").lower()
RUN = True


def stop(*_args) -> None:
    global RUN
    RUN = False


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return json.loads(response.read().decode() or "{}")
    except Exception:  # noqa: BLE001
        return {}


def load_state() -> int:
    try:
        return int(json.load(open(STATE))["since"])
    except Exception:  # noqa: BLE001
        return 0


def save_state(since: int) -> None:
    try:
        json.dump({"since": since}, open(STATE, "w"))
    except OSError:
        pass


def clean(text: str) -> str:
    """'<karottenbunker> hi' -> 'hi' (Server-Chat traegt den Absender im Text)."""
    return re.sub(r"^<[^>]+>\s*", "", text).strip()


def status_text() -> str:
    state = call("/state")
    job = call("/job/status")
    inv = call("/inventory").get("items", {})
    where = f"{state.get('pos', [0, 0, 0])[0]:.0f},{state.get('pos', [0, 0, 0])[1]:.0f},{state.get('pos', [0, 0, 0])[2]:.0f}"
    doing = job.get("detail") if job.get("active") else "gerade nichts"
    wood = inv.get("minecraft:jungle_log", 0) + inv.get("minecraft:oak_log", 0)
    return (f"Ich stehe bei {where}, HP {state.get('health', 0):.0f}. "
            f"Aktivität: {doing}. Inventar: {wood} Holz, {inv.get('minecraft:flint', 0)} Feuerstein.")


def classify(text: str) -> str:
    """Grobe Absicht. Deterministisch, kein Modell."""
    low = text.lower()
    if re.search(r"\b(hi|hallo|hey|moin|servus)\b", low):
        return "greet"
    if any(word in low for word in ("status", "was machst", "wo bist", "wie geht", "fortschritt")):
        return "status"
    if any(word in low for word in ("hilfe", "help", "was kannst", "befehle")):
        return "help"
    if any(word in low for word in ("danke", "cool", "super", "nice")):
        return "thanks"
    return "unknown"


def ask_decider(text: str) -> str:
    """Nur bei unbekannter Absicht: kostenloses Decision-Modell, sonst 'unknown'."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import decide  # noqa: PLC0415
        intent = decide.decide({"chat": text[:200], "bot": NAME}, ["greet", "status", "help", "unknown"],
                               "perplexity/pplx-decider-v1.3:free")
        return intent if intent in {"greet", "status", "help", "unknown"} else "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


REPLIES = {
    "greet": lambda who: f"Hi {who}! Ich baue am Nether-Portal. Schreib 'status' fuer Details.",
    "status": lambda who: status_text(),
    "help": lambda who: "Sag 'status', 'wo bist du' oder im Web eine Aufgabe wie 'hole 5 stein'.",
    "thanks": lambda who: "Gerne!",
    "unknown": lambda who: "Verstanden. Für Details schreib 'status'.",
}


def handle(entry: dict) -> None:
    sender = str(entry.get("from", ""))
    if not sender or sender.lower() == NAME:
        return
    text = clean(str(entry.get("text", "")))
    if not text:
        return
    addressed = NAME in text.lower()
    intent = classify(text)
    if not addressed and intent in ("unknown",):
        return  # nur auf Ansprache oder klare Fragen reagieren
    if intent == "unknown" and addressed:
        intent = ask_decider(text)
    reply = REPLIES.get(intent, REPLIES["unknown"])(sender)
    call("/chat", text=reply[:220])
    print(f"[reply] {sender}: {text[:40]!r} -> {intent}", flush=True)


def main() -> int:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    since = load_state()
    while RUN:
        data = call("/chat/inbox", since=since)
        for entry in data.get("messages", []):
            handle(entry)
            since = max(since, int(entry.get("id", 0)))
            save_state(since)
        time.sleep(2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
