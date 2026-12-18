#!/usr/bin/env python3
"""Nachtlauf: neuesten Stand holen, einen echten Lauf messen, Ergebnis eintragen und pushen. Ohne LLM.

  python3 scripts/nachtlauf.py           # bis zu 3 Stunden, pusht am Ende
  python3 scripts/nachtlauf.py --frei    # Exit 0, wenn gerade keiner laeuft, sonst 3

Ausgegeben wird nur der kurze Bericht, er kann direkt als Nachricht verschickt werden.
Exit 1: Verzeichnis nicht sauber, Bauen oder Pushen fehlgeschlagen. Exit 2: Server oder Client liefen nicht.
"""
from __future__ import annotations

import fcntl
import re
import subprocess
import sys
from pathlib import Path

import modelle

REPO = Path(__file__).resolve().parent.parent
LOCK = Path.home() / ".cache/blockmate/lauf.lock"
REPORT = REPO / "body/run/lauf/bericht.md"
RESULT = ("README.md", "docs/skilltree")


class Stop(Exception):
    def __init__(self, text: str, code: int = 1) -> None:
        super().__init__(text)
        self.code = code


def run(*command: str, code: int = 1) -> str:
    done = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
    if done.returncode:
        raise Stop(f"{' '.join(command[:4])} fehlgeschlagen:\n{(done.stdout + done.stderr)[-1500:]}", code)
    return done.stdout.strip()


def lock():
    """Haelt, solange der Prozess lebt. Die Datei bleibt liegen, sonst sperren zwei Prozesse zwei Dateien."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    handle = LOCK.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise Stop("Es läuft schon ein Testlauf, oder der Bot spielt gerade auf einem Server", 3) from None
    return handle


def bars() -> str:
    return re.search(r"```\n(.*?)```", (REPO / "README.md").read_text(encoding="utf-8"), re.S)[1].strip()


def suggestion(report: str) -> str:
    try:
        found = modelle.classify(report)
    except modelle.NoModel:
        return "nicht eingeordnet"
    return f"{found[0]} {found[1]}" if found else "unklar, Bericht lesen"


def publish() -> str:
    """Erst holen, dann eintragen: So gibt es keinen Konflikt, wenn inzwischen ein anderer Rechner gepusht hat."""
    for attempt in range(3):
        run("git", "pull", "--rebase")
        result = run(sys.executable, "body/lab/lauf.py", "--enter")
        # Der Bericht kommt mit ins Repo, sonst liegt der Beweis nur auf dem Rechner, der gelaufen ist (lauf-8).
        kept = f"docs/laeufe/{result.split(':')[0]}.md"
        run("mkdir", "-p", "docs/laeufe")
        run("cp", str(REPORT), kept)
        run("git", "add", *RESULT, kept)
        run("git", "commit", "-m", f"run: {result.split('. Tode:')[0]}")
        try:
            run("git", "push")
            return result
        except Stop:
            run("git", "reset", "--keep", "HEAD~1")  # nur der eigene Eintrag von eben
            if attempt == 2:
                raise
    raise AssertionError("unerreichbar")


def night() -> str:
    branch = run("git", "branch", "--show-current")
    if branch != "main":
        raise Stop(f"Nur auf main, nicht auf {branch}")
    if run("git", "status", "--porcelain"):
        raise Stop("Verzeichnis ist nicht sauber, jemand arbeitet noch")
    run("git", "pull", "--ff-only")
    run("./body/gradlew", "-p", "body", "build", "labCommands", "--console=plain", "-q")
    run(sys.executable, "body/lab/lauf.py", code=2)
    result = publish()
    return f"{result}\n\n{bars()}\n\nVermutliche Ursache: {suggestion(REPORT.read_text(encoding='utf-8'))}"


def main(argv: list[str]) -> int:
    if argv not in ([], ["--frei"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        with lock():
            if argv == ["--frei"]:
                return 0
            print(night())
    except Stop as error:
        print(error, file=sys.stderr)
        return error.code
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
