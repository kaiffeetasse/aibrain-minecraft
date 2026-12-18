"""Bounded tool-calling agent loop. The LLM plans and chooses tools; deterministic tools do the work.

DeepSeek Flash comes first, then OpenRouter fallback, all within the daily budget from scripts/models.py.
Every message is bounded by max steps, a wall-clock timeout and cancellation; no tool exposes raw commands.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from typing import Callable

import planner

MAX_SCHRITTE = 8
MAX_WERKZEUGE = 12
TIMEOUT = 120.0
WIEDERHOLUNG = 2
KEIN_MODELL = "I am missing a model to plan that right now."
TIMEOUT_ANTWORT = "That took too long, so I stopped."

SYSTEM = """You are the planning layer of Blockmate, a Minecraft companion (Vanilla 1.21.1, survival).
The LLM plans and decides; deterministic tools do all the work. Use only the provided tools.
Never write server commands, Minecraft commands, code or shell commands, never attack players, never destroy things.
Call a tool with JSON arguments that match its schema. Tools wait for the measured result and return compact JSON
with ok, done, delta and reason. Read reason when ok is false, do not repeat the same failing call, and answer briefly.
Use get_state to inspect the situation, get_item/bring_item for items, come_here/go_to/follow_player/wait_here/
protect_player for movement and protection, build_house/take_from_chest for confirmed build/chest work, eat/replant
for food and stumps, remember_place/forget_place for places, and update_plan for 2-6 short visible todo labels.
When the request is done, or cannot be done, answer in the player's language in at most 200 characters without a tool call."""


def bereit() -> bool:
    return planner.bereit()


def _anfrage(modell: str, nachrichten: list[dict], werkzeug_schemas: list[dict]) -> tuple[dict, dict]:
    """One OpenAI-compatible tool-calling request."""
    daten = {"model": modell, "temperature": 0, "max_tokens": 1200, "messages": nachrichten,
             "tools": werkzeug_schemas, "tool_choice": "auto"}
    if modell != planner.DEEPSEEK:
        antwort = planner._post(planner.OPENROUTER_API, planner.models._key(), daten)
    else:
        antwort = planner._post(planner.DEEPSEEK_API, planner.deepseek_schluessel(), daten)
    verbrauch = antwort.get("usage") or {}
    if modell in (planner.DEEPSEEK, planner.DEEPSEEK_OPENROUTER):
        planner._merke_kosten(modell, verbrauch)
    nachricht = antwort["choices"][0]["message"]
    if not isinstance(nachricht, dict):
        raise ValueError("missing message")
    return nachricht, verbrauch


def _denken(nachrichten: list[dict], werkzeug_schemas: list[dict], modelle: tuple[str, ...],
            frage: Callable | None, abbruch: threading.Event) -> tuple[str, dict, dict] | None:
    for modell in modelle:
        if abbruch.is_set():
            return None
        try:
            ergebnis = (frage or _anfrage)(modell, nachrichten, werkzeug_schemas)
            if isinstance(ergebnis, tuple) and len(ergebnis) == 2:
                nachricht, verbrauch = ergebnis
            else:
                nachricht, verbrauch = ergebnis, {}
            if not isinstance(nachricht, dict):
                raise ValueError("message is not an object")
            return modell, nachricht, verbrauch or {}
        except Exception as fehler:  # network trouble: try the next configured model
            print(f"[agent] {modell}: {type(fehler).__name__}: {fehler}", file=sys.stderr, flush=True)
            continue
    return None


def _tool_aufruf(werkzeuge, name: str, roh, rest: float, abbruch: threading.Event) -> tuple[dict, object]:
    if abbruch.is_set():
        return {"ok": False, "done": False, "delta": 0, "reason": "stopped"}, roh
    try:
        argumente = json.loads(roh) if isinstance(roh, str) else roh
    except (ValueError, TypeError) as fehler:
        return {"ok": False, "done": True, "delta": 0, "reason": f"invalid arguments: {str(fehler)[:80]}"}, roh
    if not isinstance(argumente, dict):
        return {"ok": False, "done": True, "delta": 0, "reason": "arguments must be a JSON object"}, argumente
    try:
        ergebnis = werkzeuge.ausfuehren(name, argumente, timeout=max(0.05, rest))
    except Exception as fehler:
        ergebnis = {"ok": False, "done": True, "delta": 0, "reason": f"{type(fehler).__name__}: {fehler}"[:160]}
    if not isinstance(ergebnis, dict):
        ergebnis = {"ok": False, "done": True, "delta": 0, "reason": "tool returned no result"}
    return ergebnis, argumente


def laufen(satz: str, werkzeuge, abbruch: threading.Event | None = None,
           spur: Callable[[dict], None] | None = None, timeout: float = TIMEOUT,
           max_schritte: int = MAX_SCHRITTE, max_werkzeuge: int = MAX_WERKZEUGE,
           modelle: tuple[str, ...] | None = None, frage: Callable | None = None) -> dict:
    """Run one bounded think/act/observe session. `frage` and `modelle` are injectable for offline tests."""
    start = time.monotonic()
    abbruch = abbruch or threading.Event()
    if hasattr(werkzeuge, "abbruch"):
        werkzeuge.abbruch = abbruch
    schemas = werkzeuge.schemas()
    info = {"model": None, "tokens": 0, "usd": 0.0, "steps": 0, "tools": 0}
    trace: list[dict] = []
    todos_geplant: list[str] = []
    antwort, ok = "", False
    try:
        zustand = werkzeuge.kurzstatus()
    except Exception:
        zustand = {"in_game": False}
    nachrichten = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"State: {json.dumps(zustand, ensure_ascii=False, separators=(',', ':'))}\n"
                                    f"Request: {satz}"},
    ]
    fehlversuche: dict[str, int] = {}
    werkzeug_aufrufe = 0
    beendet = False

    def ende(text: str, erfolg: bool) -> dict:
        return {"antwort": text[:1000], "ok": erfolg, "abgebrochen": abbruch.is_set(),
                "info": {**info, "tokens": info["tokens"], "usd": round(info["usd"], 6)},
                "trace": trace, "todos": todos_geplant}

    for runde in range(max_schritte):
        if abbruch.is_set():
            return ende("", False)
        if time.monotonic() - start >= timeout:
            return ende(TIMEOUT_ANTWORT, False)
        modelle_jetzt = tuple(planner.reihenfolge()) if modelle is None else tuple(modelle)
        if not modelle_jetzt:
            return ende(KEIN_MODELL, False)
        info["steps"] += 1
        ergebnis = _denken(nachrichten, schemas, modelle_jetzt, frage, abbruch)
        if abbruch.is_set():
            return ende("", False)
        if ergebnis is None:
            return ende(KEIN_MODELL, False)
        modell, nachricht, verbrauch = ergebnis
        info["model"] = modell
        info["tokens"] += planner._tokens(verbrauch)
        info["usd"] += planner._kosten(modell, verbrauch)
        if time.monotonic() - start >= timeout:
            return ende(TIMEOUT_ANTWORT, False)
        tool_calls = nachricht.get("tool_calls") or []
        inhalt = nachricht.get("content") or ""
        if not isinstance(tool_calls, list):
            tool_calls = []
        if not tool_calls:
            antwort = str(inhalt).strip() or "I could not answer that."
            ok = True
            beendet = True
            break
        nachrichten.append({"role": "assistant", "content": str(inhalt), "tool_calls": tool_calls})
        for index, aufruf in enumerate(tool_calls):
            if abbruch.is_set():
                return ende("", False)
            if time.monotonic() - start >= timeout:
                return ende(TIMEOUT_ANTWORT, False)
            werkzeug_aufrufe += 1
            info["tools"] = werkzeug_aufrufe
            if werkzeug_aufrufe > max_werkzeuge:
                antwort, ok, beendet = "I stopped after too many tool calls.", False, True
                break
            funktion = aufruf.get("function") if isinstance(aufruf, dict) else {}
            funktion = funktion if isinstance(funktion, dict) else {}
            name = funktion.get("name") or ""
            roh = funktion.get("arguments")
            call_id = str(aufruf.get("id") or f"call_{runde}_{index}") if isinstance(aufruf, dict) else f"call_{runde}_{index}"
            t0 = time.monotonic()
            rest = timeout - (t0 - start)
            result, argumente = _tool_aufruf(werkzeuge, str(name), roh, rest, abbruch)
            if isinstance(result.get("todos"), list):
                todos_geplant = [str(text) for text in result["todos"]]
            dauer = (time.monotonic() - t0) * 1000
            eintrag = {"tool": str(name)[:40], "args": argumente if isinstance(argumente, dict) else str(argumente)[:80],
                       "ms": round(dauer, 1), "ok": bool(result.get("ok")), "done": bool(result.get("done")),
                       "delta": result.get("delta"), "reason": str(result.get("reason") or "")[:120]}
            trace.append(eintrag)
            if spur is not None:
                try:
                    spur(eintrag)
                except Exception:
                    pass
            nachrichten.append({"role": "tool", "tool_call_id": call_id,
                                "content": json.dumps(result, ensure_ascii=False, separators=(",", ":"))})
            if not result.get("ok"):
                schluessel = f"{name}|{json.dumps(argumente, sort_keys=True, ensure_ascii=False)}"
                fehlversuche[schluessel] = fehlversuche.get(schluessel, 0) + 1
                if fehlversuche[schluessel] >= WIEDERHOLUNG:
                    antwort = str(result.get("reason") or "That did not work.")
                    ok, beendet = False, True
                    break
            if abbruch.is_set():
                return ende("", False)
        if beendet:
            break
    if abbruch.is_set():
        return ende("", False)
    if not beendet and not antwort and ok is False:
        antwort = "I stopped after too many steps."
    return ende(antwort, ok)
