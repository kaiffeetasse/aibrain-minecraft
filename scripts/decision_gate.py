#!/usr/bin/env python3
"""Decision-Gate: billige System-One-Urteile vor dem LLM.

Schicht 0  Guards (Python, kostenlos, deterministisch): HP, Hunger, Wasser.
Schicht 1  Modell: POST https://openrouter.ai/api/v1/decisions
           (Standard morph/reflex, Fallbacks liquid/d1.3-ultra, pplx-decider-flash:free)
           mit 4 typisierten Fragen: phase, should_retreat, should_eat, danger.
Schicht 2  Ergebnis als JSON + eine Zeile in state/decisions.jsonl (Kalibrierung).

Aufruf:
  python3 scripts/decision_gate.py            # Live-Zustand von :18799
  python3 scripts/decision_gate.py --json     # nur JSON
  python3 scripts/decision_gate.py --state-file s.json --no-log   # offline testen
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime

import requests

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.expanduser("~/.hermes/.env")
LOG_FILE = os.path.join(REPO, "state", "decisions.jsonl")
QUEST_FILE = os.path.join(REPO, "state", "quest.json")
API = "https://openrouter.ai/api/v1/decisions"

MODELS = os.environ.get("GATE_MODEL", "morph/reflex,liquid/d1.3-ultra,perplexity/pplx-decider-flash-v1.3:free").split(",")

# Schwellen aus docs/DECISION-GATE.md (Bench 15.12.2026)
TH_RETREAT = 0.55      # noul
TH_EAT = 0.60          # noul
TH_PHASE_CONF = 0.35   # choice-confidence
TH_PHASE_TOP = 0.60    # Top-Wahrscheinlichkeit
TH_DANGER = 2.5        # score (0..3)

QUESTIONS = {
    "phase": {"type": "choice", "instructions": "Welche Spielphase ist aktiv?",
              "criteria": {"overworld_survival": "Holz/Stein/Eisen sammeln, Haus, Basis bauen",
                           "nether_expedition": "Im Nether: Festung, Lohenruten, Enderperlen",
                           "stronghold_hunt": "Stronghold suchen, Endportal bauen",
                           "end_boss": "Im End: Endkristalle zerstoeren, Enderdrache"}},
    "should_retreat": {"type": "noul",
                       "instructions": "Soll der Bot sich zurueckziehen und heilen, statt weiterzuarbeiten?"},
    "should_eat": {"type": "noul",
                   "instructions": "Soll der Bot jetzt Nahrung zu sich nehmen?"},
    "danger": {"type": "score", "instructions": "Wie gefaehrlich ist die Lage gerade?",
               "criteria": ["entspannt", "unruhig", "gefaehrlich", "akut"]},
}


def api_key() -> str:
    if os.path.exists(ENV_FILE):
        match = re.search(r"^OPENROUTER_API_KEY=(\S+)", open(ENV_FILE).read(), re.M)
        if match:
            return match.group(1)
    return os.environ.get("OPENROUTER_API_KEY", "")


def get_json(url: str, timeout: float = 8.0) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as answer:
            return json.loads(answer.read().decode())
    except Exception as error:  # noqa: BLE001
        return {"error": str(error)[:120]}


def load_state(state_file: str | None = None) -> dict:
    if state_file:
        return json.load(open(state_file))
    st = get_json("http://127.0.0.1:18799/state")
    inv = get_json("http://127.0.0.1:18799/inventory").get("items", {})
    compact = {
        "hp": st.get("health"), "food": st.get("food"),
        "dimension": st.get("dimension"), "pos": st.get("pos"),
        "onGround": st.get("onGround"), "detail": str(st.get("detail", ""))[:120],
        "inventory": {k.replace("minecraft:", ""): v for k, v in inv.items()},
    }
    try:
        compact["quest"] = json.load(open(QUEST_FILE))
    except (OSError, ValueError):
        pass
    return compact


def guards(state: dict) -> dict:
    """Harte Regeln: kein Modell, kein Zufall."""
    out = {"retreat": None, "eat": None, "reasons": []}
    hp = state.get("hp")
    food = state.get("food")
    inventory = state.get("inventory") or {}
    food_items = ("bread", "cooked_beef", "cooked_porkchop", "cooked_chicken", "apple",
                  "carrot", "potato", "baked_potato", "golden_apple", "cooked_mutton")
    has_food = any(inventory.get(item, 0) > 0 for item in food_items)
    if isinstance(hp, (int, float)) and hp <= 10:
        out["retreat"] = True
        out["reasons"].append(f"guard:hp={hp}<=10")
    if isinstance(food, (int, float)) and food <= 14 and has_food:
        out["eat"] = True
        out["reasons"].append(f"guard:food={food}<=14")
    detail = str(state.get("detail", "")).lower()
    if "im wasser" in detail or "wasser" in detail and "raus" in detail:
        out["retreat"] = True
        out["reasons"].append("guard:im_wasser")
    return out


def ask(model: str, state: dict, timeout: float = 20.0) -> dict:
    started = time.time()
    response = requests.post(
        API, timeout=timeout,
        headers={"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json"},
        json={"model": model, "state": state, "questions": QUESTIONS})
    latency = time.time() - started
    if response.status_code != 200:
        return {"ok": False, "model": model, "latency": latency,
                "error": f"HTTP {response.status_code}: {response.text[:120]}"}
    body = response.json()
    return {"ok": True, "model": model, "latency": latency,
            "cost": float((body.get("usage") or {}).get("cost") or 0),
            "answers": body.get("answers", {})}


def decide(model_result: dict, guard: dict, state: dict) -> dict:
    answers = model_result.get("answers", {})
    retreat_noul = (answers.get("should_retreat") or {}).get("noul")
    eat_noul = (answers.get("should_eat") or {}).get("noul")
    danger = (answers.get("danger") or {}).get("score")
    phase_block = answers.get("phase") or {}
    phase = phase_block.get("choice") or ""
    probs = phase_block.get("probabilities") or {}
    top_prob = max(probs.values()) if probs else 0.0
    phase_conf = phase_block.get("confidence") or 0.0

    retreat = guard.get("retreat")
    if retreat is None:
        retreat = (retreat_noul or 0) >= TH_RETREAT
    eat = guard.get("eat")
    if eat is None:
        eat = (eat_noul or 0) >= TH_EAT
    if isinstance(danger, (int, float)) and danger >= TH_DANGER:
        retreat = True
        guard["reasons"].append(f"model:danger={danger:.2f}")
    phase_ok = bool(phase) and top_prob >= TH_PHASE_TOP and phase_conf >= TH_PHASE_CONF
    return {
        "retreat": bool(retreat), "eat": bool(eat),
        "danger": danger, "danger_retreat_prob": retreat_noul, "eat_prob": eat_noul,
        "phase": phase if phase_ok else None, "phase_confidence": phase_conf,
        "phase_top_prob": round(top_prob, 3),
        "escalate": (not phase_ok),
        "reasons": guard.get("reasons", []),
    }


def log(entry: dict) -> None:
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run(state_file: str | None = None, use_log: bool = True, models: list[str] | None = None) -> dict:
    state = load_state(state_file)
    guard = guards(state)
    chain = models or MODELS
    result = None
    for model in chain:
        attempt = ask(model, state)
        if attempt.get("ok"):
            result = attempt
            break
        result = attempt
    if result is None or not result.get("ok"):
        out = {"ok": False, "error": (result or {}).get("error", "kein Modell"), "state": state,
               "guards": guard, "retreat": bool(guard.get("retreat")), "eat": bool(guard.get("eat")),
               "escalate": True, "phase": None}
    else:
        out = {"ok": True, "model": result["model"], "latency_s": round(result["latency"], 2),
               "cost_usd": result.get("cost", 0.0), **decide(result, guard, state)}
    out["when"] = datetime.now().isoformat(timespec="seconds")
    if use_log:
        log({k: v for k, v in out.items() if k != "state"})
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="nur JSON ausgeben")
    parser.add_argument("--state-file", default=None)
    parser.add_argument("--no-log", action="store_true")
    parser.add_argument("--models", nargs="*", default=None)
    args = parser.parse_args()
    out = run(args.state_file, use_log=not args.no_log, models=args.models)
    if args.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        print(f"GATE ok={out.get('ok')} model={out.get('model')} t={out.get('latency_s')}s "
              f"cost={out.get('cost_usd')}")
        print(f"  phase={out.get('phase')} (conf {out.get('phase_confidence')}, top {out.get('phase_top_prob')})")
        print(f"  retreat={out.get('retreat')} eat={out.get('eat')} danger={out.get('danger')} "
              f"escalate={out.get('escalate')} reasons={out.get('reasons')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
