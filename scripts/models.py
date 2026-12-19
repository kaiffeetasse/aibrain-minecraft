#!/usr/bin/env python3
"""Small judgments from decision models: free first, with spend tracked and an optional daily cap.

Only for questions with fixed answers that cannot be written as a rule. If no model answers or it is unsure,
None is returned: never guess. Which model for what: docs/MODELS.md

  python3 scripts/models.py classify body/run/full/report.md   # what made the run fail?
  python3 scripts/models.py probe                              # every model on three known cases
  python3 scripts/models.py spent                              # spent today (information only unless a cap is set)

Key: OPENROUTER_API_KEY from the environment or from ~/.hermes/.env
"""
from __future__ import annotations

import datetime
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://openrouter.ai/api/v1/decisions"
MODELS = ("morph/reflex", "liquid/d1.3-ultra")


def _budget(value: str | None) -> float:
    """Tagesgrenze aus der Umgebung; leer, "unlimited" oder ungueltig heisst unbegrenzt."""
    if value is None or value.strip().lower() in ("", "unlimited", "unbegrenzt", "inf", "infinity", "off", "none"):
        return float("inf")
    try:
        limit = float(value)
    except ValueError:
        return float("inf")
    return limit if math.isfinite(limit) and limit >= 0 else float("inf")


BUDGET = _budget(os.environ.get("BLOCKMATE_BUDGET_USD"))  # je Tag, inf = unbegrenzt
LEDGER = Path.home() / ".cache/blockmate/cost.jsonl"
SURE_TOP, SURE_GAP = 0.6, 0.35  # measured on 15.12.2026
SAMPLES = {  # trimmed real cases, known answer
    "U3": "Reached: wood, stone. Deaths: was slain by Zombie; was slain by Zombie. "
          "Last hits: Zombie 4.5 while eating, no counterattack.",
    "U4": "Reached: everything up to eyes of ender. Deaths: tried to swim in lava. Last hits: lava 4.0, lava 4.0.",
    "E9": "In the End for 53 min. Dragon 200 of 200 health, 8 end crystals still stand and heal it. No death.",
}
SKILLS = Path(__file__).resolve().parent.parent / "docs/skilltree/skills.json"


class NoModel(Exception):
    """No key, budget used up or no model answered."""


def _key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    env = Path.home() / ".hermes/.env"
    if not key and env.exists():
        match = re.search(r"^OPENROUTER_API_KEY=[\"']?([^\s\"']+)", env.read_text(), re.M)
        key = match[1] if match else ""
    if not key:
        raise NoModel("OPENROUTER_API_KEY missing")
    return key


def daily_limit() -> float | None:
    """Tagesgrenze in USD, oder None wenn unbegrenzt."""
    return BUDGET if math.isfinite(BUDGET) else None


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
        raise NoModel(f"daily budget of {BUDGET} USD used up")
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
    """One of the options, or None when the model is unsure."""
    _model, answers = ask({"text": text},
                          {"wahl": {"type": "choice", "instructions": question, "criteria": options}}, models)
    answer = answers.get("wahl") or {}
    top = max((answer.get("probabilities") or {"": 0.0}).values())
    sure = top >= SURE_TOP and (answer.get("confidence") or 0) >= SURE_GAP
    return answer.get("choice") if sure and answer.get("choice") in options else None


def classify(report: str, models: tuple[str, ...] = MODELS) -> tuple[str, str] | None:
    """Skilltree ability whose absence ended the run."""
    stages = json.loads(SKILLS.read_text(encoding="utf-8"))["stages"]
    options = {s["id"]: s["title"] for s in stages if s["branch"] == "ueberleben" or s["id"] in ("M1", "E9", "E10")}
    choice = choose(report[:6000], "A Minecraft bot should defeat the Ender Dragon. Which missing ability "
                    "ended this run or held it back the most?", options, models)
    return (choice, options[choice]) if choice else None


def probe() -> int:
    good = 0
    for model in MODELS:
        for expected, report in SAMPLES.items():
            start, before = time.time(), spent()
            try:
                found = (classify(report, (model,)) or ("unsure",))[0]
            except NoModel as error:
                found = str(error)
            good += found == expected
            print(f"{model}: expected {expected}, answer {found}, {time.time() - start:.1f} s, {spent() - before:.6f} USD")
    print(f"{good} of {len(MODELS) * len(SAMPLES)} correct")
    return 0 if good else 3


def main(argv: list[str]) -> int:
    if argv == ["probe"]:
        return probe()
    if argv == ["spent"]:
        limit = daily_limit()
        cap = f" of {limit} USD" if limit is not None else " (no daily limit)"
        print(f"today {spent():.5f} USD{cap}")
        return 0
    if len(argv) == 2 and argv[0] == "classify":
        try:
            result = classify(Path(argv[1]).read_text(encoding="utf-8"))
        except NoModel as error:
            print(f"no judgment: {error}", file=sys.stderr)
            return 3
        print(f"{result[0]} {result[1]}" if result else "unclear, read the report")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
