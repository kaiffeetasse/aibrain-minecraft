#!/usr/bin/env python3
"""Waehlt die schnellen Tests passend zu den geaenderten Dateien aus.

  scripts/selection.py --suite brain --from origin/main
  scripts/selection.py --suite body/lab --from abc1234
  scripts/selection.py --suite java

Eine Aenderung an einer Python-Datei waehlt alle Tests, die sie direkt oder ueber andere Module
importieren. Aenderungen an Java-Klassen waehlen den gleichnamigen JUnit-Test, sonst alle.
Ohne --from gilt der Unterschied zu origin/main (falls vorhanden), sonst laufen alle Tests.
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SUITES = ("scripts", "brain", "body/lab")
DOCS = re.compile(r"(\.md$|^docs/|^deploy/|^\.githooks/|^\.github/|^README|^AGENTS\.md$|^CONTRIBUTING\.md$)")


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return done.stdout


def default_base() -> str | None:
    try:
        return git("merge-base", "origin/main", "HEAD").strip() or None
    except RuntimeError:
        return None


def changed_files(base: str | None) -> list[str] | None:
    """None bedeutet: Stand unbekannt, lieber alles pruefen."""
    if base is None:
        return None
    try:
        git("rev-parse", "--verify", f"{base}^{{commit}}")
        paths = git("diff", "--name-only", base).splitlines()
        paths += git("ls-files", "--others", "--exclude-standard", "--",
                     "scripts", "brain", "body/lab", "body/src").splitlines()
    except RuntimeError:
        return None
    return sorted(set(paths))


def imports(path: Path, local: set[str]) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found & local


def all_tests(root: Path, suite: str) -> list[str]:
    return sorted(f.name for f in (root / suite).glob("test_*.py"))


def selected_python(root: Path, suite: str, changed: list[str]) -> list[str]:
    folder = root / suite
    files = sorted(folder.glob("*.py"))
    tests = all_tests(root, suite)
    prefix = suite + "/"
    inside = [path for path in changed if path.startswith(prefix)]
    if any(not path.endswith(".py") and not DOCS.search(path) for path in inside):
        return tests
    touched = {Path(path).name for path in inside if path.endswith(".py")}
    if not touched:
        return []
    stems = {f.stem for f in files}
    deps = {f.stem: imports(f, stems) for f in files}
    needed = {Path(name).stem for name in touched} | {f.stem for f in files if f.name in touched}
    changed_again = True
    while changed_again:
        changed_again = False
        for stem, uses in deps.items():
            if uses & needed and stem not in needed:
                needed.add(stem)
                changed_again = True
    chosen = sorted(f"{stem}.py" for stem in needed if f"{stem}.py" in tests)
    # Eine geaenderte Datei, die kein Test importiert, ist zu wichtig fuer "kein Test".
    if not chosen and touched:
        return tests
    return chosen


def all_java(root: Path) -> list[str]:
    folder = root / "body/src/test/java"
    if not folder.exists():
        return []
    return sorted(".".join(f.relative_to(folder).with_suffix("").parts) for f in folder.rglob("*Test.java"))


def selected_java(root: Path, changed: list[str]) -> list[str]:
    tests = all_java(root)
    chosen: set[str] = set()
    java_files = ("body/build.gradle", "body/settings.gradle", "body/gradle.properties")
    for path in changed:
        if path in java_files or path.startswith("body/gradle/"):
            return tests
        if not path.startswith("body/src/"):
            continue
        if path.endswith(".java") and "/src/test/java/" in path:
            rel = path.split("/src/test/java/", 1)[1]
            chosen.add(rel[:-5].replace("/", "."))
        elif path.endswith(".java") and "/src/main/java/" in path:
            rel = path.split("/src/main/java/", 1)[1]
            bits = rel[:-5].split("/")
            test = ".".join([*bits[:-1], f"{bits[-1]}Test"])
            if test in tests:
                chosen.add(test)
            else:
                return tests
        else:
            return tests
    return sorted(chosen)


def selection(root: Path, files: list[str] | None) -> tuple[dict[str, list[str]], list[str]]:
    if files is None:
        return {suite: all_tests(root, suite) for suite in SUITES}, all_java(root)
    python = {suite: selected_python(root, suite, files) for suite in SUITES}
    java = selected_java(root, files)
    for path in files:
        if DOCS.search(path) or any(path.startswith(suite + "/") for suite in SUITES) or path.startswith("body/src/"):
            continue
        # Unbekannte Datei ausserhalb der Quellordner: sicherheitshalber die schnellen Tests.
        return {suite: all_tests(root, suite) for suite in SUITES}, all_java(root)
    return python, java


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="base")
    parser.add_argument("--suite", choices=[*SUITES, "java"], required=True)
    args = parser.parse_args(argv)
    base = default_base() if args.base is None else args.base
    files = changed_files(base)
    python, java = selection(REPO, files)
    if args.suite == "java":
        print("\n".join(java))
    else:
        print("\n".join(python[args.suite]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
