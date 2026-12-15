#!/usr/bin/env python3
"""Kleine Urteile von Decision-Modellen: kostenlos zuerst, mit hartem Tagesbudget.

Nur fuer Fragen mit festen Antworten, die sich nicht als Regel schreiben lassen. Antwortet kein Modell
oder ist es unsicher, kommt None zurueck: nie raten. Welches Modell wofuer: docs/MODELLE.md

  python3 scripts/modelle.py einordnen body/run/lauf/bericht.md   # woran ist der Lauf gescheitert?
  python3 scripts/modelle.py probe                                # jedes Modell an drei bekannten Faellen
  python3 scripts/modelle.py kosten                               # heute ausgegeben

Schluessel: OPENROUTER_API_KEY aus der Umgebung oder aus ~/.hermes/.env
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://openrouter.ai/api/v1/decisions"
MODELS = ("perplexity/pplx-decider-flash-v1.3:free", "morph/reflex", "liquid/d1.3-ultra")
BUDGET = float(os.environ.get("BLOCKMATE_BUDGET_USD", "0.05"))  # je Tag
LEDGER = Path.home() / ".cache/blockmate/kosten.jsonl"
SURE_TOP, SURE_GAP = 0.6, 0.35  # gemessen am 15.12.2026
SAMPLES = {  # gekuerzte echte Faelle, Antwort bekannt
    "U3": "Erreicht: Holz, Stein. Tode: was slain by Zombie; was slain by Zombie. "
          "Letzte Treffer: Zombie 4.5 beim Essen, kein Gegenangriff.",
    "U4": "Erreicht: alles bis Enderaugen. Tode: tried to swim in lava. Letzte Treffer: lava 4.0, lava 4.0.",
    "E9": "Im End seit 53 min. Drache 200 von 200 Leben, 8 Endkristalle stehen noch und heilen ihn. Kein Tod.",
}
SKILLS = Path(__file__).resolve().parent.parent / "docs/skilltree/skills.json"


class NoModel(Exception):
    """Kein Schluessel, Budget verbraucht oder kein Modell hat geantwortet."""


def _key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    env = Path.home() / ".hermes/.env"
    if not key and env.exists():
        match = re.search(r"^OPENROUTER_API_KEY=[\"']?([^\s\"']+)", env.read_text(), re.M)
        key = match[1] if match else ""
    if not key:
        raise NoModel("OPENROUTER_API_KEY fehlt")
    return key


def spent(day: str | None = None) -> float:
    day = day or datetime.date.today().isoformat()
    if not LEDGER.exists():
        return 0.0
    rows = [json.loads(line) for line in LEDGER.read_text().splitlines() if line]
    return sum(row["usd"] for row in rows if row["day"] == day)


def _post(model: str, state: dict, questions: dict) -> dict:
    request = urllib.request.Request(
        API, json.dumps({"model": model, "state": state, "questions": questions}).encode(),
        {"Authorization": f"Bearer {_key()}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read())


def ask(state: dict, questions: dict, models: tuple[str, ...] = MODELS) -> tuple[str, dict]:
    """(Modell, Antworten) vom ersten Modell, das antwortet."""
    if spent() >= BUDGET:
        raise NoModel(f"Tagesbudget von {BUDGET} USD verbraucht")
    problems = []
    for model in models:
        try:
            body = _post(model, state, questions)
            answers = body["answers"]
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as error:
            problems.append(f"{model}: {error}")
            continue
        cost = (body.get("usage") or {}).get("cost")
        if cost is None:  # unbekannt ist nicht kostenlos
            cost = 0.0 if model.endswith(":free") else 0.001
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as out:
            out.write(json.dumps({"day": datetime.date.today().isoformat(), "model": model, "usd": float(cost)}) + "\n")
        return model, answers
    raise NoModel("; ".join(problems))


def choose(text: str, question: str, options: dict[str, str], models: tuple[str, ...] = MODELS) -> str | None:
    """Eine der Optionen, oder None, wenn das Modell unsicher ist."""
    _model, answers = ask({"text": text},
                          {"wahl": {"type": "choice", "instructions": question, "criteria": options}}, models)
    answer = answers.get("wahl") or {}
    top = max((answer.get("probabilities") or {"": 0.0}).values())
    sure = top >= SURE_TOP and (answer.get("confidence") or 0) >= SURE_GAP
    return answer.get("choice") if sure and answer.get("choice") in options else None


def classify(report: str, models: tuple[str, ...] = MODELS) -> tuple[str, str] | None:
    """Faehigkeit aus dem Skilltree, deren Fehlen den Lauf beendet hat."""
    stages = json.loads(SKILLS.read_text(encoding="utf-8"))["stages"]
    options = {s["id"]: s["title"] for s in stages if s["branch"] == "ueberleben" or s["id"] in ("M1", "E9", "E10")}
    choice = choose(report[:6000], "Ein Minecraft-Bot sollte den Enderdrachen besiegen. Welche fehlende Faehigkeit "
                    "hat diesen Lauf beendet oder am meisten aufgehalten?", options, models)
    return (choice, options[choice]) if choice else None


def probe() -> int:
    good = 0
    for model in MODELS:
        for expected, report in SAMPLES.items():
            start, before = time.time(), spent()
            try:
                found = (classify(report, (model,)) or ("unsicher",))[0]
            except NoModel as error:
                found = str(error)
            good += found == expected
            print(f"{model}: erwartet {expected}, Antwort {found}, {time.time() - start:.1f} s, {spent() - before:.6f} USD")
    print(f"{good} von {len(MODELS) * len(SAMPLES)} richtig")
    return 0 if good else 3


def main(argv: list[str]) -> int:
    if argv == ["probe"]:
        return probe()
    if argv == ["kosten"]:
        print(f"heute {spent():.5f} von {BUDGET} USD")
        return 0
    if len(argv) == 2 and argv[0] == "einordnen":
        try:
            result = classify(Path(argv[1]).read_text(encoding="utf-8"))
        except NoModel as error:
            print(f"kein Urteil: {error}", file=sys.stderr)
            return 3
        print(f"{result[0]} {result[1]}" if result else "unklar, Bericht selbst lesen")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
