#!/usr/bin/env python3
"""Wache: die Git-Hooks. Was in AGENTS.md steht, prueft sie vor Commit und Push, ohne LLM.

  python3 scripts/wache.py commit        # pre-commit: Autor, keine Geheimnisse
  python3 scripts/wache.py push          # pre-push: nur main, check.sh gruen, body/ nur nach Labor
  python3 scripts/wache.py stempel       # schreibt check.sh nach gruenem --labor gruen
  python3 scripts/wache.py ci ALT NEU    # CI: dieselben Regeln fuer jeden gepushten Commit, auch ohne Hooks

Eingerichtet werden die Hooks von scripts/check.sh. Ueberspringen (--no-verify) nur, wenn ein Mensch es erlaubt.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AUTHOR = ("kaiffeetasse", "qyp@web.de")
ZERO = "0" * 40

SECRETS = [
    (r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{20,}", "GitHub-Token"),
    (r"\bsk-[A-Za-z0-9_-]{20,}", "API-Schluessel"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS-Schluessel"),
    (r"\bxox[abpr]-[A-Za-z0-9-]{10,}", "Slack-Token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY", "privater Schluessel"),
    (r"\b(10|192\.168|172\.(1[6-9]|2\d|3[01]))(\.\d{1,3}){2,3}\b", "Adresse im Heimnetz"),
    # 192.0.2.x, 198.51.100.x und 203.0.113.x sind fuer Beispiele reserviert (RFC 5737)
    (r"\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.)(\d{1,3}\.){3}\d{1,3}\b", "IP-Adresse"),
]
EMAIL = re.compile(r"\b\w[\w.+-]*@[\w-]+(\.[\w-]+)*\.[a-z]{2,}\b")
ALLOWED = re.compile(r"^(qyp@web\.de|noreply@anthropic\.com|.*@users\.noreply\.github\.com|.*@example\.[a-z]+)$")
OWN = ("scripts/wache.py", "scripts/test_wache.py")  # enthalten die Muster selbst
# Namen, die nicht ins oeffentliche Repo gehoeren, nur als SHA-256 des kleingeschriebenen Worts.
WORDS = {"e0f5a86d11fd8a90f4fb0c5772c9d2111858218901902fa19d95135d9230d760"}
FILES = re.compile(r"(^|/)(\.env(\..*)?|.*\.(pem|key|p12|jks|keystore)|.*truststore.*)$")


class Refused(Exception):
    pass


def git(*args: str, text_input: str | None = None) -> str:
    done = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, input=text_input)
    if done.returncode:
        raise Refused(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


# ---------- Commit

def secrets(diff: str) -> list[str]:
    """Funde in hinzugefuegten Zeilen eines Diffs: 'Datei: Art'."""
    found, path = [], "?"
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++") and path not in OWN:
            text = line[1:]
            found += [f"{path}: {kind}" for pattern, kind in SECRETS if re.search(pattern, text)]
            found += [f"{path}: E-Mail-Adresse" for m in EMAIL.finditer(text) if not ALLOWED.match(m.group())]
            found += [f"{path}: Firmenname" for word in re.findall(r"[A-Za-z]{4,}", text)
                      if hashlib.sha256(word.lower().encode()).hexdigest() in WORDS]
    return sorted(set(found))


def commit() -> None:
    name, email = config("user.name"), config("user.email")
    if (name, email) != AUTHOR:
        raise Refused(f"Autor ist {name} <{email}>, muss {AUTHOR[0]} <{AUTHOR[1]}> sein. "
                      "scripts/check.sh einmal laufen lassen, das richtet ihn ein")
    staged = git("diff", "--cached", "--name-only", "--diff-filter=AM").split()
    bad = [path for path in staged if FILES.search(path)]
    if bad:
        raise Refused("Diese Dateien gehoeren nicht ins Repo: " + ", ".join(bad))
    found = secrets(git("diff", "--cached", "-U0", "--no-color"))
    if found:
        raise Refused("Sieht nach Geheimnis oder Adresse aus, das Repo ist oeffentlich:\n  " + "\n  ".join(found))


def config(key: str) -> str:
    return subprocess.run(["git", "config", key], cwd=REPO, capture_output=True, text=True).stdout.strip()


# ---------- Labor-Stempel

def stamp_file() -> Path:
    return REPO / git("rev-parse", "--git-path", "blockmate-labor-gruen").strip()


def counts(path: str) -> bool:
    """Gehoert die Datei zum Koerper, den das Labor prueft? Texte zaehlen nicht."""
    return path.startswith("body/") and not path.endswith(".md")


def working_body() -> dict[str, str]:
    paths = [p for p in git("ls-files", "-co", "--exclude-standard", "--", "body").splitlines()
             if counts(p) and (REPO / p).is_file()]  # geloescht, aber noch nicht committet: fehlt im Stempel
    blobs = git("hash-object", "--stdin-paths", text_input="\n".join(paths) + "\n").split() if paths else []
    return dict(zip(paths, blobs))


def committed_body(sha: str) -> dict[str, str]:
    rows = git("ls-tree", "-r", sha, "--", "body").splitlines()
    return {path: meta.split()[2] for meta, path in (row.split("\t", 1) for row in rows) if counts(path)}


def stempel() -> None:
    stamp_file().write_text(json.dumps(working_body(), indent=0, sort_keys=True), encoding="utf-8")
    print("Labor-Stempel gesetzt: dieser Stand von body/ darf gepusht werden")


def unstamped(sha: str, paths: list[str]) -> list[str]:
    """Die eigenen geaenderten Dateien in body/, die in diesem Stand nicht durchs Labor gegangen sind.
    Geloeschte Dateien muessen auch im Stempel fehlen."""
    try:
        stamp = json.loads(stamp_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stamp = {}
    body = committed_body(sha)
    return sorted(path for path in paths if stamp.get(path) != body.get(path))


# ---------- Push

def push(lines: list[str], quick_check=None) -> None:
    for line in lines:
        local_ref, local, remote_ref, remote = line.split()
        if remote_ref != "refs/heads/main":
            raise Refused(f"Nur main, ohne Branches (AGENTS.md). Nicht {remote_ref}")
        if local == ZERO:
            raise Refused("main wird nicht geloescht")
        base = remote if remote != ZERO else git("merge-base", local, "origin/main").strip()
        changed = [p for p in git("diff", "--name-only", base, local).splitlines() if counts(p)]
        missing = unstamped(local, changed)  # nur die eigenen Commits, fremde Aenderungen prueft die CI
        if missing:
            raise Refused("body/ geaendert, aber dieser Stand war nicht im Labor. Erst\n"
                          "  scripts/check.sh --labor gruen\nund dann pushen. Nicht im Labor: "
                          + ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else ""))
    (quick_check or check)()


def clean_env() -> dict[str, str]:
    """Ohne GIT_DIR und Co., sonst arbeiten die Tests von check.sh im echten Repo statt in ihren eigenen."""
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def check() -> None:
    if subprocess.run(["bash", "scripts/check.sh"], cwd=REPO, stdout=subprocess.DEVNULL, env=clean_env()).returncode:
        raise Refused("scripts/check.sh ist rot")


# ---------- CI

def ci(before: str, after: str) -> list[str]:
    """Was die Hooks verhindert haetten, fuer jeden Commit zwischen before und after. Fehlen Hooks, faellt es hier auf."""
    known = before != ZERO and subprocess.run(["git", "cat-file", "-e", f"{before}^{{commit}}"], cwd=REPO,
                                                capture_output=True).returncode == 0
    commits = git("rev-list", "--no-merges", f"{before}..{after}" if known else f"{after}^!").split()
    found = []
    for sha in commits:
        name, email, subject = git("show", "-s", "--format=%an%n%ae%n%s", sha).splitlines()[:3]
        where = f"{sha[:7]} {subject[:50]}"
        if (name, email) != AUTHOR:
            found.append(f"{where}: Autor {name} <{email}>")
        added = git("show", "--format=", "--name-only", "--diff-filter=A", sha).split()
        found += [f"{where}: {path} gehoert nicht ins Repo" for path in added if FILES.search(path)]
        found += [f"{where}: {hit}" for hit in secrets(git("show", "--format=", "-U0", "--no-color", sha))]
    return found


def main(argv: list[str]) -> int:
    try:
        if argv == ["commit"]:
            commit()
        elif argv[:1] == ["push"]:
            push([line for line in sys.stdin.read().splitlines() if line.strip()])
        elif argv == ["stempel"]:
            stempel()
        elif argv[:1] == ["ci"] and len(argv) == 3:
            found = ci(argv[1], argv[2])
            if found:
                raise Refused("Diese Commits brechen die Regeln aus AGENTS.md (Hooks nicht eingerichtet?):\n  "
                              + "\n  ".join(found))
            print("Wache: alle Commits in Ordnung")
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except Refused as error:
        print(f"WACHE: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
