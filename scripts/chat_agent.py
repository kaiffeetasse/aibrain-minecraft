#!/usr/bin/env python3
"""chat_agent — Bruecke zwischen Minecraft-Chat und dem Agenten.

Ablauf: /chat/inbox pollen -> Admin? an den Bot gerichtet? -> mc_agent.run(text)
-> Antwort in den Chat. Keine Regex-NLU: die Entscheidung trifft der Orchestrator
(scripts/mc_agent.py) mit Tool-Calls auf scripts/toolbox.py.
"""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
import urllib.parse
import urllib.request

BASE = os.environ.get("CONNECTOR_URL", "http://127.0.0.1:18799")
STATE_FILE = "/tmp/chat_agent_state.json"
NAME = os.environ.get("BOT_NAME", "SuperAnii").lower()
ADMINS = {n.strip().lower() for n in os.environ.get("CHAT_ADMINS", "karottenbunker").split(",") if n.strip()}
INFO_TOOLS = {"state", "inventory", "scan", "say", "wait", "stop"}
RUN = True
BUSY = threading.Lock()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def stop(*_args) -> None:
    global RUN
    RUN = False


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return json.loads(response.read().decode() or "{}")
    except Exception:  # noqa: BLE001
        return {}


def load_since() -> int:
    try:
        return int(json.load(open(STATE_FILE))["since"])
    except Exception:  # noqa: BLE001
        return 0


def save_since(value: int) -> None:
    try:
        json.dump({"since": value}, open(STATE_FILE, "w"))
    except OSError:
        pass


def send(text: str) -> None:
    call("/chat", text=(text or "Ok.").strip()[:220])


def work(text: str, sender: str, admin: bool) -> None:
    import mc_agent  # spaet importieren: Poll startet sofort
    if not BUSY.acquire(blocking=False):
        send("Ich arbeite noch an der letzten Aufgabe.")
        return
    try:
        answer = mc_agent.run(text, sender, allowed=None if admin else INFO_TOOLS)
        print(f"[agent] {sender}: {text[:40]!r} -> {answer[:80]!r}", flush=True)
        if not getattr(mc_agent, "LAST_SAID", False):
            send(answer)
    except Exception as error:  # noqa: BLE001
        print(f"[agent] Fehler: {error}", flush=True)
        send("Da ist etwas schiefgelaufen, versuch es nochmal.")
    finally:
        BUSY.release()


def handle(entry: dict) -> None:
    sender = str(entry.get("from", ""))
    raw = str(entry.get("text", ""))
    text = raw.split("> ", 1)[-1].strip() if raw.startswith("<") else raw.strip()
    if not sender or sender.lower() == NAME or not text:
        return
    admin = sender.lower() in ADMINS
    if not admin and NAME not in text.lower():
        return  # Fremde nur, wenn sie den Bot direkt ansprechen
    threading.Thread(target=work, args=(text, sender, admin), daemon=True).start()


def main() -> int:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    since = load_since()
    while RUN:
        data = call("/chat/inbox", since=since)
        if int(data.get("next", 0)) < since:
            since = 0
            save_since(0)
        for entry in data.get("messages", []):
            handle(entry)
            since = max(since, int(entry.get("id", 0)))
            save_since(since)
        time.sleep(2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
