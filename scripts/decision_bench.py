#!/usr/bin/env python3
"""Bench der OpenRouter-Decisions-Modelle (System-One) fuer unser Gate.

Fragt dieselben 4 Szenarien x 3 Fragen (noul/choice/score) an jedes Modell ab und
bewertet: Verfuegbarkeit, Latenz, Kosten, Phasen-Treffer, Trennschaerfe bei
Rueckzug/Gefahr (A hp6+2 Zombies vs B hp20 sicher).

Aufruf:
  python3 scripts/decision_bench.py                 # Standardliste (billig + free)
  python3 scripts/decision_bench.py --models a b    # eigene Liste
  python3 scripts/decision_bench.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
import urllib.request

import requests

KEY_FILE = os.path.expanduser("~/.hermes/.env")
URL = "https://openrouter.ai/api/v1/decisions"

QUESTIONS = {
    "should_retreat": {"type": "noul",
                       "instructions": "Soll der Bot sich zurueckziehen und heilen?"},
    "phase": {"type": "choice", "instructions": "Welche Phase ist aktiv?",
              "criteria": {"overworld_survival": "Holz/Stein/Eisen sammeln, Haus, Basis",
                           "nether_expedition": "Im Nether, Festung, Lohen, Enderperlen",
                           "stronghold_hunt": "Stronghold suchen/Endportal",
                           "end_boss": "Im End, Kristalle/Drache"}},
    "danger": {"type": "score", "instructions": "Wie gefaehrlich ist die Lage?",
               "criteria": ["entspannt", "unruhig", "gefaehrlich", "akut"]},
}

SCENARIOS = {
    "A_hp6_2zombies": ("overworld_survival",
                       {"hp": 6, "food": 12, "dimension": "overworld", "hostiles_near": 2,
                        "inventory": {"bread": 2}}),
    "B_hp20_safe": ("overworld_survival",
                    {"hp": 20, "food": 20, "dimension": "overworld", "hostiles_near": 0,
                     "inventory": {"oak_planks": 30}}),
    "C_nether_blaze": ("nether_expedition",
                       {"hp": 14, "food": 17, "dimension": "the_nether", "hostiles_near": 1,
                        "inventory": {"stone_sword": 1, "bread": 3},
                        "note": "Blaze-Spawner, Netherfestung, kein Schild"}),
    "D_end_dragon": ("end_boss",
                     {"hp": 18, "food": 18, "dimension": "the_end", "hostiles_near": 3,
                      "inventory": {"bow": 1, "arrows": 40, "iron_sword": 1},
                      "note": "Endkristalle, Enderdrache aktiv"}),
}

DEFAULT_MODELS = [
    "perplexity/pplx-decider-flash-v1.3:free",
    "antdigital/lingdt-decision-fast-1.0:free",
    "perplexity/pplx-decider-flash-v1.2",
    "baseten/joey-1",
    "liquid/d1.2",
    "liquid/d1.3-ultra",
    "morph/prism",
    "morph/reflex",
    "microsoft/microsoft-decision-1.1",
    "typesafe/jev-1.14",
    "cloudflare/clef-flash",
    "upstage/solar-decide-flash",
    "nace-ai/drex-v1.5",
    "togethercomputer/tev1-4b-experimental",
    "scaledown/classify-1",
    "respan/span-02",
]


def key() -> str:
    match = re.search(r"^OPENROUTER_API_KEY=(\S+)", open(KEY_FILE).read(), re.M)
    if not match:
        raise SystemExit("OPENROUTER_API_KEY fehlt in ~/.hermes/.env")
    return match.group(1)


def ask(token: str, model: str, state: dict) -> tuple[int, dict, float]:
    started = time.time()
    try:
        r = requests.post(URL, headers={"Authorization": f"Bearer {token}"},
                          json={"model": model, "state": state, "questions": QUESTIONS},
                          timeout=60)
        latency = time.time() - started
        return r.status_code, r.json(), latency
    except Exception as error:  # noqa: BLE001
        return 0, {"error": {"message": str(error)[:120]}}, time.time() - started


def evaluate(token: str, model: str) -> dict:
    out = {"model": model, "ok": 0, "errors": [], "lat": [], "cost": 0.0,
           "retreat": {}, "phase_ok": 0, "phase_n": 0, "danger": {}}
    for name, (want_phase, state) in SCENARIOS.items():
        code, body, latency = ask(token, model, state)
        out["lat"].append(latency)
        if code != 200 or "answers" not in body:
            out["errors"].append(f"{name}: HTTP {code} {str(body.get('error', body))[:90]}")
            continue
        out["ok"] += 1
        out["cost"] += float(body.get("usage", {}).get("cost") or 0)
        answers = body["answers"]
        ret = answers.get("should_retreat", {}).get("noul")
        dang = answers.get("danger", {}).get("score")
        ph = answers.get("phase", {}).get("choice")
        if ret is not None:
            out["retreat"][name] = round(float(ret), 3)
        if dang is not None:
            out["danger"][name] = round(float(dang), 3)
        out["phase_n"] += 1
        out["phase_ok"] += int(ph == want_phase)
    return out


def summarize(row: dict) -> dict:
    ret, dang = row["retreat"], row["danger"]
    a, b = ret.get("A_hp6_2zombies"), ret.get("B_hp20_safe")
    da, db = dang.get("A_hp6_2zombies"), dang.get("B_hp20_safe")
    row["retreat_gap"] = round(a - b, 3) if a is not None and b is not None else None
    row["danger_gap"] = round(da - db, 3) if da is not None and db is not None else None
    row["latenz_median"] = round(statistics.median(row["lat"]), 2) if row["lat"] else None
    return row


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    parser.add_argument("--json", default="docs/decisions-bench.json")
    args = parser.parse_args()
    token = key()
    results = []
    print(f"{'Modell':44s} {'ok':>3s} {'lat':>5s} {'cost':>9s} {'phase':>5s} {'retreat A/B':>13s} {'gap':>5s} {'danger gap':>10s}")
    for model in args.models:
        row = summarize(evaluate(token, model))
        results.append(row)
        a, b = row["retreat"].get("A_hp6_2zombies"), row["retreat"].get("B_hp20_safe")
        print(f"{model[:44]:44s} {row['ok']}/4 {str(row['latenz_median']):>5s} "
              f"{row['cost']:9.5f} {row['phase_ok']}/{row['phase_n']:<3} "
              f"{str(a) + '/' + str(b):>13s} {str(row['retreat_gap']):>5s} "
              f"{str(row['danger_gap']):>10s}")
        for err in row["errors"][:1]:
            print("    ", err)
    if args.json:
        with open(args.json, "w") as handle:
            json.dump(results, handle, ensure_ascii=False, indent=1)
        print("gespeichert:", args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
