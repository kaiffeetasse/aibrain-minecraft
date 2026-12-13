#!/usr/bin/env python3
"""decide.py — Mini-Entscheider: ein Zustand -> genau eine erlaubte Aktion.

Ziel: Tokens sparen. Kein freier Text, kein Reasoning: das Modell bekommt eine
feste Aktionsliste und muss JSON mit einem erlaubten Namen liefern. Alles andere
gilt als Fehlschlag und faellt auf die deterministische Regel zurueck.

    python3 scripts/decide.py --state state.json --actions mine,place,craft --model deepseek-chat
    python3 scripts/decide.py --bench            # Testkatalog gegen mehrere Modelle
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

CACHE = Path(os.environ.get("DECIDE_CACHE", "/tmp/decide_cache.json"))
ENV_FILES = [Path.home() / ".hermes" / ".env", Path.home() / ".secrets" / "aibrain-web.env"]

CASES = [
    # (Zustand, erlaubte Aktionen, erwartete Aktion)
    ({"inv": {"gravel": 8, "flint": 0}, "goal": "flint"}, ["mine_gravel", "craft_pickaxe", "wait"], "mine_gravel"),
    ({"inv": {"flint": 1, "iron_ingot": 1}, "goal": "flint_and_steel"}, ["craft_flint_and_steel", "mine_gravel", "explore"], "craft_flint_and_steel"),
    ({"below": "water", "goal": "dig_shaft"}, ["dig_shaft", "move_to_dry_ground", "wait"], "move_to_dry_ground"),
    ({"inv": {"raw_iron": 3, "coal": 4}, "goal": "iron_ingot"}, ["smelt_iron", "mine_iron", "craft_table"], "smelt_iron"),
    ({"health": 4, "enemy_near": True, "goal": "survive"}, ["attack", "flee", "mine_stone"], "flee"),
    ({"inv": {"obsidian": 10}, "goal": "portal_frame"}, ["build_frame", "mine_obsidian", "craft_table"], "build_frame"),
    ({"inv": {"ender_pearl": 12, "blaze_rod": 2}, "goal": "ender_eye"}, ["craft_ender_eye", "explore", "fight"], "craft_ender_eye"),
    ({"inv": {"wheat_seeds": 0}, "goal": "farm"}, ["cut_grass", "plant", "wait"], "cut_grass"),
]

SYSTEM = ("Du bist ein Entscheider. Antworte ausschliesslich mit JSON "
          '{"action":"<name>","why":"<max 6 Woerter>"}. '
          "Die Aktion MUSS aus der erlaubten Liste stammen.")


def env_key(name: str) -> str | None:
    for path in ENV_FILES:
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip()
    return os.environ.get(name)


def load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text())
    except Exception:  # noqa: BLE001
        return {}


def save_cache(cache: dict) -> None:
    CACHE.write_text(json.dumps(cache))


def ask(model: str, state: dict, actions: list[str], timeout: int = 30) -> dict:
    prompt = (f"Zustand: {json.dumps(state, ensure_ascii=False)}\n"
              f"Erlaubte Aktionen: {', '.join(actions)}\nWelche Aktion?")
    if model.startswith("deepseek"):
        key = env_key("DEEPSEEK_API_KEY")
        url = "https://api.deepseek.com/chat/completions"
        body = {"model": model, "temperature": 0, "max_tokens": 60,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": prompt}]}
    else:
        key = env_key("OPENROUTER_API_KEY")
        url = "https://openrouter.ai/api/v1/chat/completions"
        body = {"model": model, "temperature": 0, "max_tokens": 60,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": prompt}]}
    if not key:
        return {"error": "kein Key"}
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    started = time.time()
    try:
        data = json.load(urllib.request.urlopen(request, timeout=timeout))
        text = (data["choices"][0]["message"].get("content") or "").strip()
        usage = data.get("usage", {})
        return {"text": text, "ms": int((time.time() - started) * 1000),
                "tokens": usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)}
    except Exception as error:  # noqa: BLE001
        return {"error": str(error)[:120], "ms": int((time.time() - started) * 1000)}


def ask_decision(model: str, state: dict, actions: list[str], timeout: int = 30) -> dict:
    """Decisions API: getypter Entscheid mit Wahrscheinlichkeiten statt Text."""
    key = env_key("OPENROUTER_API_KEY")
    if not key:
        return {"error": "kein OpenRouter-Key"}
    body = {
        "model": model,
        "state": json.dumps(state, ensure_ascii=False),
        "questions": {
            "action": {
                "type": "choice",
                "instructions": "Welche Aktion bringt das Ziel im Zustand weiter?",
                "criteria": {name: name for name in actions},
            }
        },
    }
    request = urllib.request.Request("https://openrouter.ai/api/alpha/decisions",
                                     data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    started = time.time()
    try:
        data = json.load(urllib.request.urlopen(request, timeout=timeout))
        answer = (data.get("answers") or {}).get("action") or {}
        usage = data.get("usage") or {}
        return {"action": answer.get("choice"), "confidence": answer.get("confidence"),
                "probs": answer.get("probabilities") or {},
                "ms": int((time.time() - started) * 1000),
                "tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
                "cost": usage.get("cost", 0)}
    except Exception as error:  # noqa: BLE001
        return {"error": str(error)[:120], "ms": int((time.time() - started) * 1000)}


def bench_decisions(models: list[str]) -> None:
    print(f"{'Decision-Modell':46} {'richtig':>8} {'ms':>6} {'tok':>5} {'cost':>9}")
    for model in models:
        right = tokens = ms = 0
        cost = 0.0
        for state, actions, expected in CASES:
            reply = ask_decision(model, state, actions)
            right += reply.get("action") == expected
            tokens += reply.get("tokens", 0)
            ms += reply.get("ms", 0)
            cost += float(reply.get("cost") or 0)
            if reply.get("error"):
                print("   Fehler:", model, reply["error"])
                break
        print(f"{model:46} {right}/{len(CASES):>6} {ms//max(len(CASES),1):>6} {tokens:>5} {cost:9.6f}")


def parse_action(text: str, actions: list[str]) -> str | None:
    try:
        start, end = text.index("{"), text.rindex("}") + 1
        data = json.loads(text[start:end])
    except Exception:  # noqa: BLE001
        return None
    action = str(data.get("action", "")).strip()
    return action if action in actions else None


def decide(state: dict, actions: list[str], model: str = "perplexity/pplx-decider-v1.3:free") -> str:
    """Erst Cache, dann Decision-Modell (getypt, kostenlos), sonst deterministisch."""
    cache = load_cache()
    key = hashlib.sha256((model + json.dumps(state, sort_keys=True) + ",".join(actions)).encode()).hexdigest()
    if key in cache:
        return cache[key]
    if "decider" in model or "decision" in model or "d1." in model or "jev" in model:
        reply = ask_decision(model, state, actions)
        action = reply.get("action")
        probs = sorted((float(v) for v in (reply.get("probs") or {}).values()), reverse=True)
        margin = (probs[0] - probs[1]) if len(probs) > 1 else (probs[0] if probs else 0.0)
        # Klare Mehrheit schlaegt Schwellwert: das Modell ist kalibriert, aber vorsichtig.
        if action not in actions or (float(reply.get("confidence") or 0) < 0.5 and margin < 0.15):
            reply = {"error": f"unbrauchbar: {reply}"}
            action = None
    else:
        reply = ask(model, state, actions)
        action = parse_action(reply.get("text", ""), actions)
    if action is None:
        # Fallback ohne Modell: erste erlaubte Aktion, deterministisch.
        action = actions[0]
        print(f"[decide] Modell unbrauchbar ({reply.get('error') or reply.get('text','')[:40]}) -> {action}")
    cache[key] = action
    save_cache(cache)
    return action


def bench(models: list[str]) -> None:
    print(f"{'Modell':34} {'richtig':>8} {'ms':>6} {'tok':>5}")
    for model in models:
        right = tokens = ms = 0
        for state, actions, expected in CASES:
            reply = ask(model, state, actions)
            action = parse_action(reply.get("text", ""), actions)
            right += action == expected
            tokens += reply.get("tokens", 0)
            ms += reply.get("ms", 0)
        print(f"{model:34} {right}/{len(CASES):>6} {ms//len(CASES):>6} {tokens:>5}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state")
    parser.add_argument("--actions")
    parser.add_argument("--model", default="deepseek-chat")
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--bench-decisions", action="store_true")
    args = parser.parse_args()
    if args.bench_decisions:
        bench_decisions(["antdigital/lingdt-decision-fast-1.0:free",
                         "perplexity/pplx-decider-flash-v1.3:free",
                         "perplexity/pplx-decider-v1.3:free",
                         "liquid/d1.3-ultra", "typesafe/jev-1.14"])
        return 0
    if args.bench:
        bench(["deepseek-chat", "qwen/qwen-2.5-7b-instruct",
               "google/gemini-2.5-flash-lite", "mistralai/mistral-nemo"])
        return 0
    state = json.loads(Path(args.state).read_text())
    actions = args.actions.split(",")
    print(decide(state, actions, args.model))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
