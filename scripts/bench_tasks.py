#!/usr/bin/env python3
"""bench_tasks — 10 Aufgaben, deterministisch gemessen (kein LLM).

Jede Aufgabe: ausfuehren -> am Weltzustand/Inventar pruefen -> Dauer + ok.
Ergebnis: docs/BENCH.md (lesbar) + docs/bench.json (maschinell).

    python3 scripts/bench_tasks.py            # alle
    python3 scripts/bench_tasks.py --only 3 --only 5
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import toolbox as tb

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs" / "bench.json"
REPORT = ROOT / "docs" / "BENCH.md"


def count(item: str) -> int:
    return int(tb.inv().get(tb.resolve(item), 0))


def task_info() -> tuple[bool, str]:
    s = tb.t_state()
    return bool(s.get("pos")), f"pos={s.get('pos')} hp={s.get('hp')}"


def task_mine_sand() -> tuple[bool, str]:
    before = count("sand")
    r = tb.t_mine("sand", 3)
    gained = count("sand") - before
    return gained >= 3, f"{gained}/3 Sand ({r.get('detail', '')})"


def task_mine_wood() -> tuple[bool, str]:
    zones = ("oak_log", "jungle_log", "birch_log", "spruce_log")
    before = sum(count(x) for x in zones)
    species = next((z for z in zones if tb.call("/scan", block=z, radius=32, limit=1).get("pos")), "oak_log")
    r = tb.t_mine(species, 2)
    after = sum(count(x) for x in zones)
    return after - before >= 2, f"{after - before}/2 Holz ({r.get('detail', species)})"


def task_craft_planks() -> tuple[bool, str]:
    before = sum(count(x) for x in ("oak_planks", "jungle_planks", "birch_planks", "spruce_planks"))
    r = tb.t_craft("oak_planks", 1)
    after = sum(count(x) for x in ("oak_planks", "jungle_planks", "birch_planks", "spruce_planks"))
    return after > before, f"Planks {before}->{after} ({r.get('detail', '')})"


def task_craft_sticks() -> tuple[bool, str]:
    before = count("stick")
    r = tb.t_craft("stick", 1)
    after = count("stick")
    return after > before, f"Sticks {before}->{after} ({r.get('detail', '')})"


def task_craft_table() -> tuple[bool, str]:
    before = count("crafting_table")
    r = tb.t_craft("crafting_table", 1)
    after = count("crafting_table")
    return after > before, f"Tisch {before}->{after} ({r.get('detail', '')})"


def task_torch() -> tuple[bool, str]:
    before = count("torch")
    detail = ""
    if count("coal") < 2:
        found = tb.t_find_coal(2)
        detail = f"Kohle {found.get('coal', 0)} ({found.get('detail', 'gesucht')}); "
        if count("coal") < 1:
            return False, detail + "keine Kohle gefunden"
    r = tb.t_craft("torch", 2)
    after = count("torch")
    return after >= before + 2, f"Fackeln {before}->{after} ({detail}{r.get('detail', '')})"


def task_plant() -> tuple[bool, str]:
    r = tb.t_make_farm(2)
    after = count("wheat_seeds")
    ok = bool(r.get("ok")) and int(r.get("planted") or 0) >= 2
    return ok, f"farmland={r.get('farmland')} gepflanzt={r.get('planted')} seeds={after} ({r.get('detail','')})"


def task_bread() -> tuple[bool, str]:
    before = count("bread")
    r = tb.t_craft("bread", 2)
    after = count("bread")
    return after >= before + 2, f"Brot {before}->{after} ({r.get('detail', '')})"


def task_deposit() -> tuple[bool, str]:
    bread = count("bread")
    if bread == 0:
        return False, "nichts zu lagern (kein Brot)"
    before = count("bread")
    r = tb.t_deposit("bread", before)
    after = count("bread")
    return after < before, f"Brot eingelagert {before}->{after} ({r.get('detail', '')})"


def task_walk_house() -> tuple[bool, str]:
    r = tb.t_walk_to_house()
    here = tb.pos()
    dist = ((here[0] - 677) ** 2 + (here[2] + 491) ** 2) ** 0.5
    return dist <= 5, f"Abstand zum Haus {dist:.1f} ({r.get('detail', '')})"


def task_build_wall() -> tuple[bool, str]:
    here = tb.pos()
    base = (int(here[0]) + 3, int(here[1]), int(here[2]) + 3)
    r = tb.t_build_structure("wall", base[0], base[1], base[2])
    return bool(r.get("ok")), f"{r.get('placed')}/{r.get('planned')} Blöcke"


def task_tunnel() -> tuple[bool, str]:
    r = tb.t_dig_tunnel("north", 2)
    return bool(r.get("ok")), f"{r.get('blocks')} Blöcke gegraben"


TASKS = [
    ("info", "Zustand und Inventar lesen", task_info),
    ("mine_sand", "3 Sand abbauen", task_mine_sand),
    ("mine_wood", "2 Holz abbauen", task_mine_wood),
    ("craft_planks", "Bretter craften", task_craft_planks),
    ("craft_sticks", "Stöcke craften", task_craft_sticks),
    ("craft_table", "Werkbank craften", task_craft_table),
    ("torch", "2 Fackeln craften", task_torch),
    ("plant", "2 Weizen pflanzen", task_plant),
    ("bread", "2 Brot backen", task_bread),
    ("deposit", "Brot in die Kiste legen", task_deposit),
    ("walk_house", "Zum Haus laufen", task_walk_house),
    ("build_wall", "3x2-Wand bauen", task_build_wall),
    ("tunnel", "2 Blöcke Stollen graben", task_tunnel),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, action="append")
    args = parser.parse_args()
    chosen = [t for i, t in enumerate(TASKS) if not args.only or (i + 1) in args.only]
    results = []
    for name, title, fn in chosen:
        started = time.time()
        try:
            ok, detail = fn()
        except Exception as error:  # noqa: BLE001
            ok, detail = False, f"Ausnahme: {str(error)[:100]}"
        index = next(i for i, t in enumerate(TASKS, 1) if t[0] == name)
        results.append({"task": name, "title": title, "index": index, "ok": bool(ok),
                        "seconds": round(time.time() - started, 1), "detail": detail})
        print(f"{index:2d} {'OK  ' if ok else 'FAIL'} {title:28} {results[-1]['seconds']:6.1f}s  {detail[:70]}", flush=True)

    passed = sum(r["ok"] for r in results)
    payload = json.dumps({"when": time.strftime("%Y-%m-%d %H:%M"), "passed": passed,
                          "total": len(results), "results": results}, indent=2, ensure_ascii=False)
    if args.only:
        # Teillauf darf den offiziellen Score (BENCH.md/bench.json) NICHT ueberschreiben.
        (ROOT / "state" / "bench_partial.json").write_text(payload)
        print(f"ERGEBNIS {passed}/{len(results)} (Teillauf, Score unveraendert)")
        return 0
    RESULTS.write_text(payload)
    lines = [f"# Bench {time.strftime('%Y-%m-%d %H:%M')}", "", f"**{passed}/{len(results)} bestanden**", "",
             "| Aufgabe | ok | Dauer | Detail |", "|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['title']} | {'✅' if r['ok'] else '❌'} | {r['seconds']}s | {r['detail'][:80]} |")
    REPORT.write_text("\n".join(lines) + "\n")
    print(f"ERGEBNIS {passed}/{len(results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
