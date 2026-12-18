#!/usr/bin/env python3
"""Nightly run: pull the latest state, measure a real run, enter the result and push. Without LLM.

  python3 scripts/nightly.py           # up to 3 hours, pushes at the end
  python3 scripts/nightly.py --free    # exit 0 when nothing is running right now, otherwise 3

Only the short report is printed; it can be sent as a message directly.
Exit 1: working tree not clean, build or push failed. Exit 2: server or client did not run.
"""
from __future__ import annotations

import fcntl
import re
import subprocess
import sys
from pathlib import Path

import models

REPO = Path(__file__).resolve().parent.parent
LOCK = Path.home() / ".cache/blockmate/run.lock"
REPORT = REPO / "body/run/full/report.md"
RESULT = ("README.md", "docs/skilltree")


class Stop(Exception):
    def __init__(self, text: str, code: int = 1) -> None:
        super().__init__(text)
        self.code = code


def run(*command: str, code: int = 1) -> str:
    done = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
    if done.returncode:
        raise Stop(f"{' '.join(command[:4])} failed:\n{(done.stdout + done.stderr)[-1500:]}", code)
    return done.stdout.strip()


def lock():
    """Haelt, solange der Prozess lebt. Die Datei bleibt liegen, sonst sperren zwei Prozesse zwei Dateien."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    handle = LOCK.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise Stop("A test run is already running, or the bot is playing on a server", 3) from None
    return handle


def bars() -> str:
    return re.search(r"```\n(.*?)```", (REPO / "README.md").read_text(encoding="utf-8"), re.S)[1].strip()


def suggestion(report: str) -> str:
    try:
        found = models.classify(report)
    except models.NoModel:
        return "not classified"
    return f"{found[0]} {found[1]}" if found else "unclear, read the report"


def publish() -> str:
    """Pull first, then enter: no conflict if another machine pushed in the meantime."""
    for attempt in range(3):
        run("git", "pull", "--rebase")
        result = run(sys.executable, "body/lab/run.py", "--enter")
        # The report is committed too, otherwise the proof only lives on the machine that ran it (run-8).
        kept = f"docs/runs/{result.split(':')[0]}.md"
        run("mkdir", "-p", "docs/runs")
        run("cp", str(REPORT), kept)
        run("git", "add", *RESULT, kept)
        run("git", "commit", "-m", f"run: {result.split('. Deaths:')[0]}")
        try:
            run("git", "push")
            return result
        except Stop:
            run("git", "reset", "--keep", "HEAD~1")  # only our own entry from just now
            if attempt == 2:
                raise
    raise AssertionError("unreachable")


def night() -> str:
    branch = run("git", "branch", "--show-current")
    if branch != "main":
        raise Stop(f"Only on main, not on {branch}")
    if run("git", "status", "--porcelain"):
        raise Stop("Working tree is not clean, someone is still working")
    run("git", "pull", "--ff-only")
    run("./body/gradlew", "-p", "body", "build", "labCommands", "--console=plain", "-q")
    run(sys.executable, "body/lab/run.py", code=2)
    result = publish()
    return f"{result}\n\n{bars()}\n\nLikely cause: {suggestion(REPORT.read_text(encoding='utf-8'))}"


def main(argv: list[str]) -> int:
    if argv not in ([], ["--free"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        with lock():
            if argv == ["--free"]:
                return 0
            print(night())
    except Stop as error:
        print(error, file=sys.stderr)
        return error.code
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
