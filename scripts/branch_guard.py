#!/usr/bin/env python3
"""Branch-Disziplin für dieses Repo: lange Neben-Branches früh gegen main ziehen.

Hintergrund: Der 26.4-Port lag ~10 Stunden neben `main`, am Ende kollidierten
`BotCommands.java` (Guard-Command aus main vs. neue 26.4-Argument-API) und
`docs/ROADMAP.md` — ein Konflikt, der bei täglichem Nachziehen nicht entstanden wäre.

Aufrufe:
  python3 scripts/branch_guard.py report              # Tabelle: ahead/behind/Alter
  python3 scripts/branch_guard.py sync [--branch X]   # origin/main in Branch mergen, pushen
  python3 scripts/branch_guard.py prune [--apply]     # vollständig gemergte Remote-Branches löschen

Regeln (report):
  * `behind > 20` oder Alter > 3 Tage  → "stale" (Exit 1 im check.sh --full)
  * `ahead == 0`                       → "merged" (Löschkandidat)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STALE_BEHIND = 20
STALE_DAYS = 3


def git(*args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], cwd=str(cwd or ROOT), text=True, capture_output=True)
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} fehlgeschlagen:\n{result.stderr.strip()}")
    return result


def branches() -> list[str]:
    git("fetch", "--prune", "origin", check=False)
    output = git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin").stdout
    return [
        name.removeprefix("origin/")
        for name in output.split()
        if name not in ("origin/HEAD", "origin/main") and name.startswith("origin/")
    ]


def stats(branch: str) -> tuple[int, int, int]:
    ahead = int(git("rev-list", "--count", f"origin/main..origin/{branch}").stdout.strip() or 0)
    behind = int(git("rev-list", "--count", f"origin/{branch}..origin/main").stdout.strip() or 0)
    stamp = int(git("log", "-1", "--format=%ct", f"origin/{branch}").stdout.strip() or 0)
    age_days = max(0, int((time.time() - stamp) / 86400))
    return ahead, behind, age_days


def command_report(_: argparse.Namespace) -> int:
    rows = []
    stale = 0
    for branch in branches():
        ahead, behind, age = stats(branch)
        state = "merged" if ahead == 0 else ("stale" if behind > STALE_BEHIND or age > STALE_DAYS else "ok")
        if state == "stale":
            stale += 1
        rows.append((branch, ahead, behind, age, state))
    if not rows:
        print("keine Neben-Branches — sauber")
        return 0
    print(f"{'branch':32} {'ahead':>5} {'behind':>6} {'tage':>4}  status")
    for branch, ahead, behind, age, state in sorted(rows, key=lambda row: -row[2]):
        print(f"{branch:32} {ahead:>5} {behind:>6} {age:>4}  {state}")
    if stale:
        print(f"\n{stale} Branch(es) stale (> {STALE_BEHIND} Commits hinter main oder > {STALE_DAYS} Tage alt)")
        print("Nachziehen: python3 scripts/branch_guard.py sync")
        return 1
    return 0


def command_sync(args: argparse.Namespace) -> int:
    targets = [args.branch] if args.branch else [b for b in branches() if stats(b)[0] > 0]
    failures = 0
    for branch in targets:
        ahead, behind, age = stats(branch)
        if ahead == 0:
            print(f"{branch}: bereits vollständig in main — nichts zu mergen")
            continue
        print(f"{branch}: {ahead} ahead, {behind} behind → merge origin/main")
        with tempfile.TemporaryDirectory() as tmp:
            worktree = Path(tmp) / "wt"
            git("worktree", "add", "--quiet", "--detach", str(worktree), f"origin/{branch}")
            merge = git("merge", "--no-edit", "origin/main", cwd=worktree, check=False)
            if merge.returncode != 0:
                git("merge", "--abort", cwd=worktree, check=False)
                print(f"  KONFLIKT in {branch}: manuell lösen (git merge origin/main)")
                tail = (merge.stdout + merge.stderr).strip().splitlines()
                if tail:
                    print(f"  {tail[-1][:160]}")
                failures += 1
            else:
                git("push", "origin", f"HEAD:{branch}", cwd=worktree)
                print(f"  ok — {branch} ist wieder auf Stand von main")
            git("worktree", "remove", "--force", str(worktree), check=False)
    return 1 if failures else 0


def command_prune(args: argparse.Namespace) -> int:
    for branch in branches():
        ahead, _, _ = stats(branch)
        if ahead != 0:
            continue
        if args.apply:
            git("push", "origin", "--delete", branch)
            print(f"gelöscht: {branch}")
        else:
            print(f"Löschkandidat: {branch} (mit --apply löschen)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    report = sub.add_parser("report")
    report.set_defaults(func=command_report)
    sync = sub.add_parser("sync")
    sync.add_argument("--branch")
    sync.set_defaults(func=command_sync)
    prune = sub.add_parser("prune")
    prune.add_argument("--apply", action="store_true")
    prune.set_defaults(func=command_prune)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
