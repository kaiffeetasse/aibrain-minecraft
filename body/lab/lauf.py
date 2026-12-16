#!/usr/bin/env python3
"""Echter Lauf (T3): frische Welt, Auftrag "spiel durch", keine Befehle, kein LLM, 0 Tokens.

  cd body && ./gradlew labCommands
  python3 lab/lauf.py                  # bis 150 Minuten, Bericht in run/lauf/bericht.md
  python3 lab/lauf.py --write          # zusaetzlich in den Skilltree eintragen
  python3 lab/lauf.py --enter          # nur eintragen: den letzten ganzen Lauf aus run/lauf/eintrag.json
  python3 lab/lauf.py --minutes 5      # kurzer Probelauf (zaehlt nicht, geht nicht mit --write)

Exit 0: der Lauf wurde gemessen, egal wie weit er kam. Exit 2: Server oder Client liefen nicht.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import signal
import subprocess
import sys
import time

from world import BODY, Lab, LabError

BOT = "LabBot"
REPO = BODY.parent
RUNS = REPO / "docs/skilltree/runs.json"
OUT = BODY / "run/lauf"
FULL = 150          # Minuten
EVERY = 10          # Sekunden zwischen zwei Messungen
STILL = 600         # Sekunden auf der Stelle, dann ist Schluss
MAX_DEATHS = 3
TOOLS = {"E1": "wooden_pickaxe", "E2": "stone_pickaxe", "E3": "iron_pickaxe", "E4": "diamond_pickaxe"}
DEATH = re.compile(rf"\](?::| \(\w+\)) {BOT} ((?:was|died|drowned|burned|fell|hit the|tried to|starved|suffocated|"
                   r"went up|blew up|walked into|experienced|froze|discovered|withered|didn't want|left the confines).*)")


def stages(timeline: list[dict], dragon_dead: bool) -> dict[str, int]:
    """Erreichte Etappen mit Sekunde. Die Beweise stehen in docs/skilltree/skills.json."""
    reached: dict[str, int] = {}
    saw_crystals = False
    for row in timeline:
        inv, dim = row["inv"], row["dim"]
        # Aus einer Rute werden zwei Pulver, aus einem Pulver ein Enderauge.
        rods = inv.get("blaze_rod", 0) + (inv.get("blaze_powder", 0) + inv.get("ender_eye", 0)) / 2
        saw_crystals = saw_crystals or bool(row["crystals"])
        now = {**{stage: tool in inv for stage, tool in TOOLS.items()},
               "E5": dim == "the_nether", "E6": rods >= 6, "E7": inv.get("ender_eye", 0) >= 12,
               "E8": dim == "the_end", "E9": saw_crystals and row["crystals"] == 0}
        for stage, ok in now.items():
            if ok:
                reached.setdefault(stage, row["t"])
    if dragon_dead and timeline:
        reached["E10"] = timeline[-1]["t"]
    return reached


def stands_still(timeline: list[dict]) -> bool:
    if not timeline or timeline[-1]["t"] - timeline[0]["t"] < STILL:
        return False
    last = timeline[-1]
    return all(math.dist(last["pos"], row["pos"]) < 4 for row in timeline if row["t"] >= last["t"] - STILL)


def deaths(server_log: list[str]) -> list[str]:
    return [m[1] for m in map(DEATH.search, server_log) if m]


def inventory(answer: str) -> dict[str, int]:
    """Gegenstaende der obersten Ebene; Inhalte von Beuteln und Verzauberungen stehen tiefer."""
    items: dict[str, int] = {}
    depth, start = 0, 0
    for i, char in enumerate(answer):
        if char in "[{":
            depth += 1
            if depth == 2:
                start = i
        elif char in "]}":
            depth -= 1
            if depth == 1:
                part = re.sub(r"components: \{.*\}(?=, |\})", "", answer[start:i + 1])
                name, count = re.search(r'id: "minecraft:(\w+)"', part), re.search(r"count: (\d+)", part)
                if name:
                    items[name[1]] = items.get(name[1], 0) + int(count[1] if count else 1)
    return items


def entry(runs: list[dict], reached: dict[str, int], died: list[str], end: str, commit: str) -> dict:
    number = max([int(m[1]) for r in runs if (m := re.fullmatch(r"lauf-(\d+)", r["id"]))], default=0) + 1
    return {"id": f"lauf-{number}", "date": datetime.date.today().isoformat(), "kind": "drache",
            "version": f"1.21.1, body {commit}", "reached": sorted(reached, key=lambda s: int(s[1:])),
            "xray": True,  # AltoClef kennt Erze, die es nicht sehen kann
            "deaths": died, "end": end}


def enter() -> str:
    """Traegt den gemessenen Lauf ein. Die Nummer entsteht erst hier, ein anderer Rechner kann schneller gewesen sein."""
    run = json.loads((OUT / "eintrag.json").read_text(encoding="utf-8"))
    runs = json.loads(RUNS.read_text(encoding="utf-8"))
    old, run["id"] = run["id"], entry(runs, {}, [], "", "")["id"]
    text = (OUT / "bericht.md").read_text(encoding="utf-8")
    (OUT / "bericht.md").write_text(text.replace(old, run["id"], 1), encoding="utf-8")
    rows = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in [*runs, run])
    RUNS.write_text(f"[\n{rows}\n]\n", encoding="utf-8")
    subprocess.run([sys.executable, REPO / "scripts/skilltree.py"], check=True, stdout=subprocess.DEVNULL)
    return summary(run)


def summary(run: dict) -> str:
    return (f"{run['id']}: {run['end']}. Erreicht: {', '.join(run['reached']) or 'nichts'}. "
            f"Tode: {'; '.join(run['deaths']) or 'keine'}")


def measure(lab: Lab, second: int) -> dict:
    position = re.findall(r"(-?[\d.]+)d", lab.rc(f"data get entity {BOT} Pos")[0])
    dimension = re.search(r'"minecraft:(\w+)"', lab.rc(f"data get entity {BOT} Dimension")[0])
    if len(position) != 3 or not dimension:
        raise LabError(f"{BOT} ist nicht im Spiel\n{lab.tail()}")
    crystals = None
    if dimension[1] == "the_end":
        answer = lab.rc("execute in minecraft:the_end if entity @e[type=minecraft:end_crystal]")[0]
        count = re.search(r"[Cc]ount: (\d+)", answer)
        crystals = int(count[1]) if count else 0
    return {"t": second, "pos": [round(float(p), 1) for p in position], "dim": dimension[1],
            "hp": lab.number(BOT, "Health"), "food": int(lab.number(BOT, "foodLevel")), "crystals": crystals,
            "inv": inventory(lab.rc(f"data get entity {BOT} Inventory")[0])}


def play(lab: Lab, minutes: float) -> tuple[list[dict], list[str], bool, str]:
    (lab.client / "altoclef/command.txt").write_text("@gamer")
    lab.wait(lambda: "[lab] Befehl @gamer" in lab.client_log.read_text(errors="replace"), 60, "Auftrag kommt nicht an")
    timeline: list[dict] = []
    start = time.time()
    with (OUT / "timeline.jsonl").open("w") as out:
        while True:
            log = lab.server_log.read_text(errors="replace").splitlines()
            died, dragon = deaths(log), any(f"{BOT} has made the advancement [Free the End]" in line for line in log)
            timeline.append(measure(lab, round(time.time() - start)))
            out.write(json.dumps(timeline[-1]) + "\n")
            out.flush()
            passed = round((time.time() - start) / 60)
            for reason, stop in ((f"Drache besiegt nach {passed} min", dragon),
                                 (f"{MAX_DEATHS} Tode, Schluss nach {passed} min", len(died) >= MAX_DEATHS),
                                 (f"Stillstand nach {passed} min", stands_still(timeline)),
                                 (f"nach {passed} min beendet", time.time() - start >= minutes * 60)):
                if stop:
                    return timeline, died, dragon, reason
            time.sleep(EVERY)


def report(timeline: list[dict], run: dict, reached: dict[str, int], client_log: list[str]) -> str:
    """Kurz genug fuer ein kleines Modell: was erreicht, woran gescheitert, was direkt davor geschah."""
    last = timeline[-1]
    lines = [f"# {run['id']}: {run['end']}", "", f"Version: {run['version']}", "",
             "Erreicht: " + (", ".join(f"{s} ({t // 60} min)" for s, t in sorted(reached.items(), key=lambda x: x[1]))
                             or "nichts"),
             "Tode: " + ("; ".join(run["deaths"]) or "keine"),
             f"Zuletzt: {last['dim']} {last['pos']}, Leben {last['hp']}, Hunger {last['food']}", "",
             "Inventar: " + (", ".join(f"{n} {name}" for name, n in sorted(last["inv"].items())) or "leer"), ""]
    damage = [line[line.index("[dmg]"):] for line in client_log if "[dmg]" in line][-15:]
    # Die Aufgabenkette ist lang; vorn steht immer dasselbe, interessant ist das Ende.
    tasks = list(dict.fromkeys("..." + line[-160:] for line in client_log if "[lab] Aufgabe" in line))[-5:]
    return "\n".join(lines + ["## Letzte Treffer", "", *damage, "", "## Letzte Aufgaben", "", *tasks, ""])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, default=FULL)
    parser.add_argument("--write", action="store_true", help="in docs/skilltree/runs.json eintragen")
    parser.add_argument("--enter", action="store_true", help="nicht spielen, nur den letzten ganzen Lauf eintragen")
    args = parser.parse_args()
    if args.enter:
        print(enter())
        return 0
    if args.write and args.minutes < FULL:
        parser.error(f"--write nur mit vollen {FULL} Minuten, sonst verfaelscht der Lauf den Balken")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    OUT.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            check=True).stdout.strip()
    try:
        with Lab(flat=False) as lab:
            timeline, died, dragon, end = play(lab, args.minutes)
            client_log = lab.client_log.read_text(errors="replace").splitlines()
    except LabError as error:
        print(f"Lauf abgebrochen: {error}", file=sys.stderr)
        return 2
    runs = json.loads(RUNS.read_text(encoding="utf-8"))
    reached = stages(timeline, dragon)
    run = entry(runs, reached, died, end, commit)
    (OUT / "bericht.md").write_text(report(timeline, run, reached, client_log), encoding="utf-8")
    (OUT / "eintrag.json").unlink(missing_ok=True)
    if args.minutes >= FULL:  # kurze Probelaeufe zaehlen nicht
        (OUT / "eintrag.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
    print(enter() if args.write else summary(run))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
