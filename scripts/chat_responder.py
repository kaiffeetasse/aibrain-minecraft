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
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("CONNECTOR_URL", "http://127.0.0.1:18799")
STATE = "/tmp/chat_responder_state.json"
NAME = os.environ.get("BOT_NAME", "SuperAnii").lower()
# Nur diese Spieler duerfen per Chat Auftraege geben (Komma-Liste).
ADMINS = {n.strip().lower() for n in os.environ.get("CHAT_ADMINS", "karottenbunker").split(",") if n.strip()}
MATERIALS = {"sand": "minecraft:sand", "stein": "minecraft:stone", "stone": "minecraft:stone",
             "holz": "minecraft:oak_log", "log": "minecraft:oak_log", "erde": "minecraft:dirt",
             "dirt": "minecraft:dirt", "kies": "minecraft:gravel", "gravel": "minecraft:gravel"}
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
    if any(word in low for word in ("warum", "wieso", "weshalb", "nichts los", "nichts?")):
        return "why"
    if any(word in low for word in ("danke", "cool", "super", "nice")):
        return "thanks"
    if re.search(r"\b(baue|bau|hole|mine|grab|sammle|geh|mach|platziere)\b", low):
        return "task"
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
    "task": lambda who: "Aufträge nehme ich über die Web-Konsole an (aibrain.kai.gg). Hier im Chat gebe ich nur Auskunft.",
    "why": lambda who: ("Weil mein Plan gerade am Wasser haengt: unter mir ist eine Wasserzelle, "
                        "dort grabe ich keinen Schacht. Naechster Schritt ist trockener Boden. " + status_text()),
    "unknown": lambda who: "Verstanden. Für Details schreib 'status'.",
}


HOUSE = (677, 66, -491)  # Tuermitte des Hauses, aus BAUKASTEN
DOORS = ("minecraft:jungle_door", "minecraft:oak_door", "minecraft:spruce_door",
         "minecraft:birch_door", "minecraft:acacia_door", "minecraft:dark_oak_door")


def walk_to(target: tuple[int, int, int], timeout: float = 90) -> bool:
    """Etappenweise hinlaufen: A*, sonst geradeaus. Kein LLM."""
    end = time.time() + timeout
    while time.time() < end:
        here = call("/state").get("pos") or [0, 0, 0]
        dx, dz = target[0] - here[0], target[2] - here[2]
        dist = (dx * dx + dz * dz) ** 0.5
        if dist <= 3:
            return True
        leg = min(16, dist)
        call("/goto", x=int(here[0] + dx / dist * leg), y=int(here[1]), z=int(here[2] + dz / dist * leg))
        moved_from = (here[0], here[2])
        time.sleep(2)
        after = call("/state").get("pos") or here
        if abs(after[0] - moved_from[0]) < 1 and abs(after[2] - moved_from[1]) < 1:
            call("/move", x=int(here[0] + dx / dist * leg), y=int(here[1]), z=int(here[2] + dz / dist * leg))
            time.sleep(2)
    return False


def use_door(text: str) -> None:
    """Tuer oeffnen/schliessen: naechste Tuer suchen und rechtsklicken."""
    for door in DOORS:
        found = call("/scan", block=door, radius=12, limit=1)
        pos = (found.get("pos") or [None])[0]
        if pos:
            used = call("/use", x=pos[0], y=pos[1], z=pos[2])
            verb = "geschlossen" if any(w in text.lower() for w in ("schließ", "zu", "close")) else "geöffnet"
            call("/chat", text=(f"Tür {verb}." if used.get("ok") else "Ich komme nicht an die Tür heran."))
            return
    call("/chat", text="Ich sehe hier keine Tür in der Nähe.")


def run_come(text: str, sender: str) -> None:
    """'komm her' / 'folge mir' / 'komm ins haus' — hinlaufen und melden."""
    low = text.lower()
    if "haus" in low:
        target = HOUSE
        call("/chat", text="Ich komme zum Haus.")
    else:
        other = call("/player", name=sender)
        if not other.get("ok"):
            call("/chat", text=f"Ich sehe dich gerade nicht ({other.get('detail', 'unbekannt')}).")
            return
        target = tuple(int(v) for v in other["pos"])
        call("/chat", text=f"Ich komme zu dir, {sender}.")
    ok = walk_to(target[:3], timeout=120)
    call("/chat", text="Bin da." if ok else "Ich komme nicht durch — hier ist der Weg blockiert.")


LLM_ACTIONS = {
    "mine": "Blöcke abbauen: args {material, count}",
    "come": "Zu einem Spieler oder zum Haus laufen: args {target: 'player'|'haus'}",
    "door": "Tür öffnen/schließen: args {mode: 'open'|'close'}",
    "say": "Etwas in den Chat sagen: args {text}",
    "stop": "Aktuelle Aktion stoppen: keine args",
    "status": "Status berichten: keine args",
    "none": "Nichts tun, nur antworten: args {text}",
}


def llm_decide(text: str, sender: str) -> dict:
    """Unbekannter Admin-Text -> LLM waehlt eine erlaubte Aktion (JSON, klein)."""
    key = None
    for line in open("/home/kai/.hermes/.env"):
        if line.startswith("DEEPSEEK_API_KEY="):
            key = line.split("=", 1)[1].strip()
            break
    if not key:
        return {"action": "none", "args": {"text": "Ich habe keinen Modellschlüssel."}}
    state = call("/state")
    inv = {k.split(":")[-1]: v for k, v in call("/inventory").get("items", {}).items() if v}
    system = ("Du steuerst einen Minecraft-Spieler. Antworte NUR mit JSON "
              '{"action":"<name>","args":{...},"say":"<kurzer Satz>"}. '
              "Erlaubte Aktionen: " + "; ".join(f"{k}: {v}" for k, v in LLM_ACTIONS.items()))
    user = (f"Spieler {sender} sagt: {text!r}\n"
            f"Zustand: pos={[round(v) for v in state.get('pos', [0, 0, 0])]}, hp={state.get('health')}, "
            f"inventar={dict(sorted(inv.items(), key=lambda kv: -kv[1])[:8])}")
    body = {"model": "deepseek-chat", "temperature": 0, "max_tokens": 150,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    request = urllib.request.Request("https://api.deepseek.com/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    try:
        data = json.load(urllib.request.urlopen(request, timeout=25))
        raw = (data["choices"][0]["message"].get("content") or "").strip()
        start, end = raw.index("{"), raw.rindex("}") + 1
        plan = json.loads(raw[start:end])
        if plan.get("action") not in LLM_ACTIONS:
            return {"action": "none", "args": {"text": "Das kann ich noch nicht."}, "raw": raw[:120]}
        return plan
    except Exception as error:  # noqa: BLE001
        return {"action": "none", "args": {"text": "Ich habe dich nicht verstanden."}, "error": str(error)[:100]}


def log_missing_tool(text: str, sender: str, plan: dict) -> None:
    """Unbekannte Wünsche sammeln, damit daraus ein echtes Tool gebaut wird."""
    path = Path(__file__).resolve().parent.parent / "docs" / "CHAT-TOOLS-BACKLOG.md"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"- [{time.strftime('%Y-%m-%d %H:%M')}] {sender}: {text!r} "
                         f"-> LLM: {plan.get('action')} / {str(plan.get('args'))[:80]}\n")
    except OSError:
        pass


def execute_plan(text: str, sender: str, plan: dict) -> None:
    action = plan.get("action", "none")
    args = plan.get("args") or {}
    if action == "say":
        call("/chat", text=str(args.get("text") or plan.get("say") or "")[:220])
        return
    # Kein Vorab-Satz: die Aktionen (come/door/mine/...) melden ihr Ergebnis selbst,
    # sonst kommen zwei Nachrichten hintereinander.
    if action == "mine":
        material = str(args.get("material", "")).lower()
        count = int(args.get("count", 1) or 1)
        run_task(f"hole {count} {material}", sender)
    elif action == "come":
        run_come("komm her" if str(args.get("target", "player")) == "player" else "komm ins haus", sender)
    elif action == "door":
        use_door("schließ" if str(args.get("mode", "close")) == "close" else "öffne")
    elif action == "say":
        call("/chat", text=str(args.get("text", ""))[:220])
    elif action == "stop":
        call("/stop")
    elif action == "status":
        call("/chat", text=status_text())


def run_task(text: str, sender: str) -> None:
    """Deterministischer Auftrag aus dem Chat: kein LLM, feste Muster."""
    low = text.lower()
    match = re.search(r"\b(?:hole|mine|grab|sammle)\s+(\d+)\s+([a-zäöü]+)", low)
    if match:
        count, material = int(match.group(1)), match.group(2)
        candidates = []
        block = MATERIALS.get(material)
        if material in ("holz", "log", "wood"):
            # Nach Menge sortieren: die Holzart mit den meisten Zielen zuerst.
            scored = []
            for candidate in ("minecraft:oak_log", "minecraft:jungle_log", "minecraft:birch_log",
                              "minecraft:spruce_log", "minecraft:acacia_log", "minecraft:dark_oak_log"):
                found = call("/scan", block=candidate, radius=32, limit=1)
                if found.get("pos"):
                    scored.append((int(found.get("count") or 0), candidate))
            candidates = [c for _, c in sorted(scored, reverse=True)]
        elif block:
            candidates.append(block)
        if not candidates:
            call("/chat", text=f"{material} kenne ich noch nicht.")
            return

        call("/chat", text=f"Okay {sender}, ich hole {count} {material}.")
        best = 0
        for block in candidates:
            start = call("/inventory").get("items", {}).get(block, 0)
            started = call("/job", block=block, count=count, radius=32)
            if not started.get("ok"):
                continue
            end = time.time() + 120
            while time.time() < end:
                status = call("/job/status")
                if not status.get("active"):
                    break
                time.sleep(2)
            if status.get("active"):
                call("/stop")
            gained = call("/inventory").get("items", {}).get(block, 0) - start
            best = max(best, gained)
            if gained >= count:
                call("/chat", text=f"Fertig: {gained}/{count} {material}.")
                return
        call("/chat", text=f"Nur {best}/{count} {material}: hier ist kaum erreichbares Gelände.")

    if re.match(r"\s*(schließ|schliess|oeffne|öffne|mach)\b.*(tür|tuer|door)|\s*(tür|tuer)\s*(zu|auf)?\s*$", low):
        use_door(text)
        return

    if re.search(r"\b(komm|folge|her)\b", low):
        run_come(text, sender)
        return

    match = re.match(r"^sag\s+(.+)$", text, re.IGNORECASE)
    if match:
        call("/chat", text=match.group(1)[:220])
        return

    if low.strip() in ("stopp", "stop", "halt"):
        call("/stop")
        call("/chat", text="Gestoppt.")
        return

    call("/chat", text="Das kann ich noch nicht. Ich kann: 'hole N sand|stein|holz|kies', 'sag ...', 'stopp', 'status'.")


def handle(entry: dict) -> None:
    sender = str(entry.get("from", ""))
    if not sender or sender.lower() == NAME:
        return
    text = clean(str(entry.get("text", "")))
    if not text:
        return
    low = text.lower()
    # Freigabe: Admin-Spieler duerfen Auftraege geben (nur sie). Alles, was wie
    # ein Befehl aussieht, laeuft in einem Thread, damit der Poll weiterlaeuft.
    is_admin = sender.lower() in ADMINS
    command = re.match(r"\s*(hole|mine|grab|sammle|sag|stopp|stop|halt|komm|folge|her)\b", low)
    # Tür nur, wenn die Nachricht mit einer Tür-Handlung beginnt ("schließ die tür"),
    # nicht bei "stell dich neben die tür".
    door = re.match(r"\s*(schließ|schliess|oeffne|öffne|mach)\b.*(tür|tuer|door)|\s*(tür|tuer)\s*(zu|auf)?\s*$", low)
    if is_admin and (command or door):
        print(f"[task] {sender}: {text[:60]!r}", flush=True)
        threading.Thread(target=run_task, args=(text, sender), daemon=True).start()
        return
    addressed = NAME in low
    question = "?" in text or any(w in low for w in ("warum", "wieso", "was ", "wie ", "wo ", "wer ", "wann "))
    intent = classify(text)
    if sender.lower() in ADMINS and intent == "unknown" and not question:
        # Admin-Text NIE verwerfen: an das LLM geben, das eine erlaubte Aktion waehlt.
        plan = llm_decide(text, sender)
        print(f"[llm] {sender}: {text[:40]!r} -> {plan.get('action')}", flush=True)
        if plan.get("action") == "none":
            log_missing_tool(text, sender, plan)
            call("/chat", text=str((plan.get("args") or {}).get("text") or "Das kann ich noch nicht."))
            return
        execute_plan(text, sender, plan)
        return
    # Auf Ansprache ODER jede Frage antworten - Schweigen wirkt wie "kaputt".
    if not addressed and not question and intent in ("unknown",):
        return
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
        # Client neu gestartet -> Zaehler beginnt wieder bei 0; alten Stand verwerfen.
        if int(data.get("next", 0)) < since:
            since = 0
            save_state(0)
        for entry in data.get("messages", []):
            handle(entry)
            since = max(since, int(entry.get("id", 0)))
            save_state(since)
        time.sleep(2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
