#!/usr/bin/env python3
"""Survey: what can an ordinary player ask for, and what really happens? Writes docs/CAPABILITIES.md.

Plays survey_cases.py in the real game. Every sentence goes in through the web UI's own address, like typing it into the
page. What counts is the state on the server, not what the bot says.

  cd body && ./gradlew labCommands
  python3 lab/survey.py                         # everything, rules only, 0 tokens, about 1 hour
  python3 lab/survey.py --model                 # like the live service: the model gets what the rules do not understand
  python3 lab/survey.py --only sleep,farm-milk  # just these, while you build them
  python3 lab/survey.py --area Farming --write  # enter the results in docs/capabilities.json and docs/CAPABILITIES.md
  python3 lab/survey.py --table                 # do not play, only rebuild the table from docs/capabilities.json

Not a test: red lines are expected, they are the to-do list. Skilltree checkmarks come only from lab.py.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import re
import signal
import sys
import time
import urllib.request

import talk
from survey_cases import AREAS, CASES, Case
from talk import BOT, KAI, WEB_PORT, amount
from wait import where
from world import API_PORT, BODY, Lab, LabError

sys.path.insert(0, str(BODY.parent / "brain"))
from understand import verstehe  # noqa: E402

DATA = BODY.parent / "docs/capabilities.json"
PAGE = BODY.parent / "docs/CAPABILITIES.md"
BEGIN, END = "<!-- survey:begin, written by body/lab/survey.py -->", "<!-- survey:end -->"
OPEN = ("plant", "wartet", "laeuft")
VERDICTS = {"works": "✅ works", "wrong": "⚠️ says done, is not", "failed": "🟠 tries, fails", "no": "❌ cannot"}


def page(path: str, data: dict | None = None) -> dict:
    """The same requests the web page sends."""
    request = urllib.request.Request(f"http://127.0.0.1:{WEB_PORT}{path}", None if data is None else json.dumps(data).encode(),
                                     {"Content-Type": "application/json", "X-Blockmate": "1"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def body(lab, path: str) -> dict:
    request = urllib.request.Request(f"http://127.0.0.1:{API_PORT}{path}", headers={"X-Blockmate-Token": lab.api_token})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def meadow(lab, setup: tuple[str, ...]) -> None:
    """Fresh meadow as in talk.prepare, then what the case needs."""
    page("/api/stopp", {})
    lab.rc("difficulty peaceful", "kill @e[type=!player]", "kill @e[type=item]", "time set day", f"clear {BOT}", f"clear {KAI}",
           f"effect clear {BOT}", f"gamemode survival {KAI}", f"effect give {BOT} minecraft:instant_health 1 10",
           f"execute in minecraft:overworld run tp {BOT} 0 -60 0 0 0", f"tp {KAI} 12 -60 0 90 0",
           "fill -20 -60 -20 20 -54 20 minecraft:air", "fill -20 -63 -20 20 -62 20 minecraft:dirt",
           "fill -20 -61 -20 20 -61 20 minecraft:grass_block", "kill @e[type=item]",
           f"give {BOT} minecraft:iron_shovel", f"give {BOT} minecraft:cooked_beef 16", *setup)
    lab.rc("scoreboard objectives add labJumps minecraft.custom:minecraft.jump")
    time.sleep(2)


def passed(lab, condition: str) -> tuple[bool, int]:
    answer = lab.rc(f"execute if {condition}")[0]
    count = re.search(r"[Cc]ount: (\d+)", answer)
    return "passed" in answer, int(count[1]) if count else 0


def jumps(lab) -> int:
    answer = lab.rc(f"scoreboard players get {BOT} labJumps")[0]
    match = re.search(r"has (\d+)", answer)
    return int(match[1]) if match else 0


def check(lab, part: str, said: list[str], orders: list[dict], before: list[float],
          before_jumps: int = 0) -> tuple[bool, str]:
    """(holds, what the server says)"""
    kind, _, rest = part.partition(" ")
    words = rest.split()
    if kind in ("kai", "bot", "lost"):
        held = amount(lab, KAI if kind == "kai" else BOT, words[0])
        return held == 0 if kind == "lost" else held >= int(words[1]), f"{'Kai' if kind == 'kai' else 'bot'} has {held} {words[0]}"
    if kind == "either":
        held = amount(lab, KAI, words[0]) + amount(lab, BOT, words[0])
        return held >= int(words[1]), f"Kai and bot have {held} {words[0]}"
    if kind == "block":
        return passed(lab, f"block {' '.join(words[:3])} minecraft:{words[3]}")[0], f"{words[3].split('[')[0]} at {' '.join(words[:3])}"
    if kind in ("none", "count"):
        number = passed(lab, f"entity @e[type=minecraft:{words[0]}]")[1]
        return number == 0 if kind == "none" else number >= int(words[1]), f"{number} {words[0]}"
    if kind == "near":
        distance = math.dist(where(lab, BOT), where(lab, KAI))
        return distance <= float(words[0]), f"{distance:.0f} blocks from Kai"
    if kind == "away":
        distance = math.dist(where(lab, BOT), before)
        return distance >= float(words[0]), f"bot moved {distance:.0f} blocks"
    if kind == "at":
        x, _, z = where(lab, BOT)
        return math.dist((x, z), (float(words[0]) + 0.5, float(words[1]) + 0.5)) <= 4, f"bot at {x:.0f} {z:.0f}"
    if kind == "worn":
        worn = lab.rc(f"data get entity {BOT} Inventory")[0]
        selected = int(lab.number(BOT, "SelectedItemSlot"))
        slots = [int(slot) for slot, item in re.findall(r'Slot: (-?\d+)b, id: "minecraft:(\w+)"', worn) if item == words[0]] \
            + [int(slot) for item, slot in re.findall(r'id: "minecraft:(\w+)"[^{}]*Slot: (-?\d+)b', worn) if item == words[0]]
        return any(slot >= 100 or slot < 0 or slot == selected for slot in slots), f"{words[0]} in slot {slots or 'none'}"
    if kind == "asleep":
        return "has the following" in lab.rc(f"data get entity {BOT} SleepingX")[0], "SleepingX on the server"
    if kind == "potion":
        data = lab.rc(f"data get entity {BOT} Inventory")[0]
        ok = 'id: "minecraft:potion"' in data and f"minecraft:{words[0]}" in data
        return ok, f"{words[0]} potion in inventory"
    if kind == "enchanted":
        data = lab.rc(f"data get entity {BOT} Inventory")[0]
        has_item = re.search(r'id: "minecraft:' + words[0] + '"', data)
        has_ench = "minecraft:enchantments" in data
        return bool(has_item and has_ench), f"{words[0]} enchanted"
    if kind == "tamed":
        data = lab.rc(f"data get entity @e[type=minecraft:{words[0]},limit=1]")[0]
        return bool(re.search(r"Owner|Tame", data)), f"{words[0]} tamed"
    if kind == "dim":
        dimension = re.search(r'"minecraft:(\w+)"', lab.rc(f"data get entity {BOT} Dimension")[0])
        return bool(dimension) and dimension[1] == rest, f"in {dimension[1] if dimension else '?'}"
    if kind == "jumped":
        now = jumps(lab)
        return now > before_jumps, f"jumped {now - before_jumps}x"
    if kind == "reply":
        # "Completed: eat something" only repeats the wish
        return any(re.search(rest, text) for text in said if not text.startswith("Completed: ")), "reply"
    if kind == "idle":
        moved = math.dist(before, where(lab, BOT))
        return moved <= 2 and not any(order["etappen"] for order in orders), f"moved {moved:.0f}"
    raise ValueError(f"unknown check: {part}")


def rules(lab, sentence: str) -> bool:
    """Do the rules in brain/understand.py understand it, without a model?"""
    state = page("/api/stand")["zustand"]
    return verstehe(sentence, KAI, body(lab, "/gegenstaende"), [KAI, BOT], state["inventar"], {}).art != "unklar"


def busy(state: dict) -> bool:
    """An order is open, or the blueprint search has not answered yet."""
    last = next((entry["text"] for entry in reversed(state["protokoll"]) if entry["von"] == "Blockmate"), "")
    return any(order["status"] in OPEN for order in state["auftraege"]) or last.startswith("Searching blueprint")


def play(lab, case: Case) -> dict:
    meadow(lab, case.setup)
    english, german = rules(lab, case.en), rules(lab, case.de)
    start, first = time.time(), page("/api/stand")
    seen, number, before = len(first["protokoll"]), max([a["nr"] for a in first["auftraege"]] or [0]), where(lab, BOT)
    before_jumps = jumps(lab)
    for position, sentence in enumerate((case.en, *case.then)):
        page("/api/auftrag", {"text": sentence})
        time.sleep(2)
        hurry = case.gap if position < len(case.then) else 0
        end = time.time() + (hurry or case.wait or case.limit)
        while time.time() < end and busy(page("/api/stand")):
            time.sleep(1)
    time.sleep(3)  # what was thrown can only be picked up after 2 seconds
    now = page("/api/stand")
    said = [entry["text"] for entry in now["protokoll"][seen:] if entry["von"] == "Blockmate"] if len(now["protokoll"]) < 200 \
        else [entry["text"] for entry in now["protokoll"] if entry["von"] == "Blockmate" and entry["zeit"] >= start - 1]
    orders = [a for a in now["auftraege"] if a["nr"] > number]
    results = [check(lab, part.strip(), said, orders, before, before_jumps) for part in case.check.split(";")]
    page("/api/stopp", {})
    good, planned = all(ok for ok, _ in results), [a for a in orders if a["etappen"]]
    finished = bool(planned) and all(a["status"] == "fertig" for a in planned)
    verdict = "works" if good else "wrong" if finished else "failed" if planned else "no"
    return {"verdict": verdict, "rules": english, "rules_de": german,
            "by": "rules" if english else "model" if planned else "-",
            "plan": [stage["text"] for a in planned for stage in a["etappen"]][:8],
            "said": [text for text in said if not text.startswith("On it: ")][-3:], "why": [a["grund"] for a in planned if a["grund"]],
            "measured": [what for _, what in results], "seconds": round(time.time() - start), "date": datetime.date.today().isoformat()}


def cell(text: str, most: int = 140) -> str:
    text = re.sub(r"\s+", " ", text).replace("|", "/")
    return text if len(text) <= most else text[:most - 1] + "…"


def table(results: dict) -> str:
    lines = [f"Measured on {max((r['date'] for r in results.values()), default='-')} in the real game (Minecraft 1.21.1), "
             f"{len(results)} wishes: " + ", ".join(f"{sum(r['verdict'] == key for r in results.values())} {name}"
                                                  for key, name in VERDICTS.items()) + ".", "",
             "| Area | " + " | ".join(VERDICTS.values()) + " |", "|---|" + "---|" * len(VERDICTS)]
    for area in AREAS:
        mine = [results[c.id]["verdict"] for c in CASES if c.area == area and c.id in results]
        if mine:
            lines.append(f"| [{area}](#{area.lower().replace(' ', '-')}) | " + " | ".join(str(mine.count(key) or "") for key in VERDICTS) + " |")
    for area in AREAS:
        rows = [c for c in CASES if c.area == area and c.id in results]
        if not rows:
            continue
        lines += ["", f"### {area}", "", "| Wish | Result | Understood by | German | What happened | Id |", "|---|---|---|---|---|---|"]
        for c in rows:
            r = results[c.id]
            what = "; ".join(r["measured"]) if r["verdict"] == "works" else " ".join((r["why"] or r["said"])[-1:]) or "no answer"
            if r["verdict"] in ("wrong", "failed"):
                what = f"plan: {', '.join(r['plan'][:3])}. Server: {'; '.join(r['measured'])}. {what}"
            lines.append(f"| \"{cell(c.en)}\"{' → ' + cell(' → '.join(c.then)) if c.then else ''} | {VERDICTS[r['verdict']]} | {r['by']} "
                         f"| {'yes' if r['rules_de'] else 'no'} | {cell(what, 220)} | `{c.id}` |")
    return "\n".join(lines)


def enter(new: dict) -> None:
    results = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    results = {c.id: new.get(c.id) or results[c.id] for c in CASES if c.id in new or c.id in results}
    DATA.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    old = PAGE.read_text(encoding="utf-8") if PAGE.exists() else f"# What works and what does not\n\n{BEGIN}\n{END}\n"
    head, _, rest = old.partition(BEGIN)
    PAGE.write_text(f"{head}{BEGIN}\n{table(results)}\n{END}{rest.partition(END)[2]}", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", default="", help="ids, separated by commas")
    parser.add_argument("--area", choices=AREAS)
    parser.add_argument("--model", action="store_true", help="let the model answer what the rules do not understand")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--table", action="store_true")
    args = parser.parse_args()
    if args.table:
        enter({})
        return 0
    wanted = set(filter(None, args.only.split(",")))
    if unknown := wanted - {c.id for c in CASES}:
        parser.error(f"unknown: {', '.join(sorted(unknown))}")
    cases = [c for c in CASES if (not wanted or c.id in wanted) and (not args.area or c.area == args.area)]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    os.environ["BLOCKMATE_PLANS"] = str(BODY / "run/client/plans")  # what the model finds on the net stays in the lab
    for name in ("blockmate_built.txt", "blockmate_chests.txt"):  # what earlier lab runs built is not his in this world
        (BODY / "run/client/altoclef" / name).unlink(missing_ok=True)
    try:
        with Lab() as lab:
            lab.model = args.model
            talk.team(lab)
            for case in cases:
                result = play(lab, case)
                print(f"{result['verdict']:7} {case.id:18} {result['seconds']:4}s {case.en!r} " + json.dumps(
                    {k: result[k] for k in ("by", "rules_de", "plan", "said", "why", "measured")}, ensure_ascii=False), flush=True)
                if args.write:
                    enter({case.id: result})
    except LabError as error:
        print(f"Survey aborted: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
