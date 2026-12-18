#!/usr/bin/env python3
"""Skilltree: rechnet den Fortschritt aus und schreibt die Seiten.

Quelle sind drei Dateien in docs/skilltree/: skills.json (was es gibt),
runs.json (echte Laeufe), tests.json (letztes Testergebnis). Balken und Haken
setzt nur dieses Skript.

  python3 scripts/skilltree.py           # Seiten und README-Block schreiben
  python3 scripts/skilltree.py --check   # Exit 1, wenn etwas veraltet ist
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

START = "<!-- skilltree:start -->"
END = "<!-- skilltree:end -->"
LAST = 5  # so viele Laeufe zaehlen
NEEDED = {"T1": 1, "T2": 8}  # so viele Durchgaenge braucht ein gruener Test
BRANCHES = ("drache", "meister", "ueberleben", "blockmate")
PAGES = {
    "vanilla.md": ("Vanilla", ("drache", "meister")),
    "ueberleben.md": ("Überleben", ("ueberleben",)),
    "blockmate.md": ("Blockmate", ("blockmate",)),
}
NOTE = "<!-- Erzeugt von scripts/skilltree.py, nicht von Hand ändern -->"


def load(folder: Path) -> dict:
    return {name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("skills", "runs", "tests")}


def _stages(data: dict, *branches: str) -> list[dict]:
    return [s for s in data["skills"]["stages"] if not branches or s["branch"] in branches]


def validate(data: dict) -> list[str]:
    problems, ids, checks = [], set(), set()
    for stage in _stages(data):
        sid = stage["id"]
        if sid in ids:
            problems.append(f"{sid}: doppelt")
        ids.add(sid)
        if stage["branch"] not in BRANCHES:
            problems.append(f"{sid}: unbekannter Ast {stage['branch']}")
        if not stage["checks"]:
            problems.append(f"{sid}: kein Test")
        for check, text in stage["checks"].items():
            if not check.startswith(f"{sid}."):
                problems.append(f"{check}: gehört nicht zu {sid}")
            if text[:3] not in ("T1 ", "T2 "):
                problems.append(f"{check}: Text muss mit T1 oder T2 beginnen")
            checks.add(check)
    dragon = {s["id"] for s in _stages(data, "drache")}
    for sid in data["skills"]["next"]:
        if sid not in ids:
            problems.append(f"next: {sid} gibt es nicht")
    seen = set()
    for run in data["runs"]:
        if run["id"] in seen:
            problems.append(f"{run['id']}: doppelt")
        seen.add(run["id"])
        if run["kind"] not in ("drache", "versuch"):
            problems.append(f"{run['id']}: unbekannte Art {run['kind']}")
            continue
        tried = dragon if run["kind"] == "drache" else set(run["tried"])
        problems += [f"{run['id']}: {sid} gibt es nicht" for sid in sorted(tried - ids)]
        problems += [f"{run['id']}: {sid} erreicht, aber nicht versucht" for sid in run["reached"] if sid not in tried]
    problems += [f"tests.json: {check} gibt es nicht" for check in data["tests"] if check not in checks]
    return problems


def evidence(data: dict, repo: Path) -> list[str]:
    """Jeder Haken braucht einen Test, den es gibt: T1 nennt Testklassen oder test_*.py, T2 eine Lage in lab.py."""
    texts = {check: text for s in _stages(data) for check, text in s["checks"].items()}
    lab = (repo / "body/lab/lab.py").read_text(encoding="utf-8")
    problems = []
    for check, result in data["tests"].items():
        note = result.get("note", "")
        if texts.get(check, "")[:2] == "T2":
            if f'"{check}":' not in lab:
                problems.append(f"tests.json: {check} ist T2, steht aber nicht in CHECKS in body/lab/lab.py")
            continue
        java = [f"{name}.java" for name in re.findall(r"\b[A-Z]\w*Test\b", note)]
        python = re.findall(r"\btest_\w+\.py\b", note)
        if not java + python:
            problems.append(f"tests.json: {check} nennt keinen Test, etwa 'body, ShieldTest'")
        for name in java:
            if not any((repo / "body/src/test").rglob(name)):
                problems.append(f"tests.json: {check} nennt {name}, den gibt es nicht in body/src/test")
        for name in python:
            if not any(any((repo / folder).rglob(name)) for folder in ("brain", "scripts", "body/lab")):
                problems.append(f"tests.json: {check} nennt {name}, den gibt es nicht")
    return problems


def is_green(check_id: str, data: dict) -> bool:
    result = data["tests"].get(check_id)
    if not result:
        return False
    text = next(s["checks"][check_id] for s in _stages(data) if check_id in s["checks"])
    return result["passed"] == result["of"] and result["of"] >= NEEDED[text[:2]]


def recent(stage: dict, data: dict) -> list[dict]:
    """Die letzten Laeufe, in denen diese Etappe dran war (runs.json ist zeitlich sortiert)."""
    if stage["branch"] == "drache":
        runs = [r for r in data["runs"] if r["kind"] == "drache"]
    else:
        runs = [r for r in data["runs"] if r["kind"] == "versuch" and stage["id"] in r["tried"]]
    return runs[-LAST:]


def stage_points(stage_id: str, data: dict) -> float:
    stage = next(s for s in _stages(data) if s["id"] == stage_id)
    checks = list(stage["checks"])
    if stage["branch"] == "drache":
        checks += [c for s in _stages(data, "ueberleben") for c in s["checks"]]
    tests = sum(is_green(c, data) for c in checks) / len(checks)
    reached = sum(stage_id in r["reached"] for r in recent(stage, data)) / LAST
    return 5 * tests + 5 * reached


def bars(data: dict) -> dict[str, int]:
    def percent(*branches: str) -> int:
        points = [stage_points(s["id"], data) for s in _stages(data, *branches)]
        return int(sum(points) * 10 / len(points) + 1e-9) if points else 0

    clean = any(r["kind"] == "drache" and "E10" in r["reached"] and not r["xray"] for r in data["runs"])
    limit = 100 if clean else 99
    return {"drache": min(limit, percent("drache")),
            "vanilla": min(limit, percent("drache", "meister")),
            "blockmate": percent("blockmate")}


def draw(percent: int) -> str:
    """20 Kaestchen. Voll nur bei 100 %, leer nur bei 0 %."""
    full = 20 if percent >= 100 else min(19, max(percent > 0, round(percent / 5)))
    return "█" * full + "░" * (20 - full)


def readme_block(data: dict) -> str:
    value = bars(data)
    rows = [("Drachen-Run", "drache"), ("Vanilla gesamt", "vanilla"), ("Blockmate", "blockmate")]
    lines = ["```"]
    lines += [f"{name:<16}{draw(value[key])} {value[key]:>3} %" for name, key in rows]
    lines += [f"{'Mods':<16}später", "```", ""]
    stages = {s["id"]: s for s in _stages(data)}
    following = [f"{sid} {stages[sid]['title']}" for sid in data["skills"]["next"]]
    if following:
        lines += [f"**Als Nächstes:** {', '.join(following)}", ""]
    lines += ["| Bereich | Tests grün | Im echten Spiel geschafft |", "|---|---|---|"]
    for page, (title, branches) in PAGES.items():
        group = _stages(data, *branches)
        checks = [c for s in group for c in s["checks"]]
        green = sum(is_green(c, data) for c in checks)
        done = sum(any(s["id"] in r["reached"] for r in data["runs"]) for s in group)
        real = "zählt bei jedem Drachen-Run mit" if branches == ("ueberleben",) else f"{done} von {len(group)}"
        lines.append(f"| [{title}](docs/skilltree/{page}) | {green} von {len(checks)} | {real} |")
    lines.append("| [Mods](docs/skilltree/mods.md) | später | später |")
    return "\n".join(lines)


def insert_block(text: str, block: str) -> str:
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"README braucht genau einmal {START} und danach {END}")
    return text[:text.index(START) + len(START)] + f"\n{block}\n" + text[text.index(END):]


def page(title: str, branches: tuple[str, ...], data: dict) -> str:
    lines = [f"# Skilltree: {title}", "", NOTE, "",
             "✅ Test grün, ⬜ offen. **T1** prüft reine Logik ohne Minecraft, "
             "**T2** spielt die Lage im Testlabor nach (8 von 8 Durchgängen müssen klappen).", ""]
    group = None
    for stage in _stages(data, *branches):
        if stage["group"] != group:
            group = stage["group"]
            lines += [f"## {group}", ""]
        lines += [f"### {stage['id']} {stage['title']}", ""]
        if stage["branch"] == "ueberleben":
            lines += [f"Warum: {stage['proof']}", ""]
        else:
            runs = recent(stage, data)
            reached = sum(stage["id"] in r["reached"] for r in runs)
            lines += [f"Beweis im echten Spiel: {stage['proof']}", "",
                      f"Punkte: **{stage_points(stage['id'], data):.1f} von 10**, "
                      f"geschafft in {reached} der letzten {LAST} Läufe ({len(runs)} gelaufen)", ""]
        for check, text in stage["checks"].items():
            result = data["tests"].get(check)
            extra = f" ({result['passed']} von {result['of']}, {result['date']})" if result else ""
            lines.append(f"- {'✅' if is_green(check, data) else '⬜'} `{check}` {text}{extra}")
        lines.append("")
    if "drache" in branches:
        lines += ["## Echte Läufe", "", "| Lauf | Datum | Version | Erreicht | Tode | X-Ray | Ende |",
                  "|---|---|---|---|---|---|---|"]
        for r in data["runs"]:
            if r["kind"] == "drache":
                lines.append(f"| {r['id']} | {r['date']} | {r['version']} | {', '.join(r['reached'])} | "
                             f"{'; '.join(r['deaths']) or 'keine'} | {'ja' if r['xray'] else 'nein'} | {r['end']} |")
        lines.append("")
    return "\n".join(lines)


def render(repo: Path) -> dict[Path, str]:
    folder = repo / "docs/skilltree"
    data = load(folder)
    problems = validate(data)
    if problems:
        raise ValueError("Skilltree fehlerhaft:\n  " + "\n  ".join(problems))
    files = {folder / name: page(title, branches, data) for name, (title, branches) in PAGES.items()}
    files[folder / "mods.md"] = (f"# Skilltree: Mods\n\n{NOTE}\n\nBeginnt nach Vanilla. Ziel: Ein Mekanism-Reaktor "
                                 "läuft sicher. Die Aufgaben werden festgelegt, wenn es so weit ist.\n")
    readme = repo / "README.md"
    files[readme] = insert_block(readme.read_text(encoding="utf-8"), readme_block(data))
    return files


def outdated(repo: Path) -> list[str]:
    return [str(path.relative_to(repo)) for path, text in render(repo).items()
            if not path.exists() or path.read_text(encoding="utf-8") != text]


def main(argv: list[str]) -> int:
    repo = Path(__file__).resolve().parent.parent
    try:
        old = outdated(repo)
        if "--check" in argv:
            missing = evidence(load(repo / "docs/skilltree"), repo)
            print("\n".join(missing) or "Jeder Haken hat einen Test")
            print("veraltet: " + ", ".join(old) if old else "Skilltree aktuell")
            return 1 if old or missing else 0
        for path, text in render(repo).items():
            path.write_text(text, encoding="utf-8")
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    print(readme_block(load(repo / "docs/skilltree")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
