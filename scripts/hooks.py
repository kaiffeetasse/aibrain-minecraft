#!/usr/bin/env python3
"""Guard: the Git hooks. They check the rules in AGENTS.md before commit and push, without LLM.

  python3 scripts/hooks.py commit        # pre-commit: author, no secrets
  python3 scripts/hooks.py push          # pre-push: main only, check.sh all
  python3 scripts/hooks.py ci OLD NEW    # CI: same rules for every pushed commit, even without hooks

The hooks are installed by scripts/check.sh. Skip (--no-verify) only when a human allows it.
The full lab suite runs daily in CI, not on every push.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AUTHOR = ("kaiffeetasse", "qyp@web.de")
ZERO = "0" * 40

SECRETS = [
    (r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{20,}", "GitHub token"),
    (r"\bsk-[A-Za-z0-9_-]{20,}", "API key"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
    (r"\bxox[abpr]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY", "private key"),
    (r"\b(10|192\.168|172\.(1[6-9]|2\d|3[01]))(\.\d{1,3}){2,3}\b", "home network address"),
    # 192.0.2.x, 198.51.100.x und 203.0.113.x sind fuer Beispiele reserviert (RFC 5737)
    (r"\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.)(\d{1,3}\.){3}\d{1,3}\b", "IP address"),
]
EMAIL = re.compile(r"\b\w[\w.+-]*@[\w-]+(\.[\w-]+)*\.[a-z]{2,}\b")
ALLOWED = re.compile(r"^(qyp@web\.de|noreply@anthropic\.com|.*@users\.noreply\.github\.com|.*@example\.[a-z]+)$")
OWN = ("scripts/hooks.py", "scripts/test_hooks.py")  # contain the patterns themselves
# Names that do not belong in the public repo, only as SHA-256 of the lowercased word.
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
    """Findings in added lines of a diff: 'file: kind'."""
    found, path = [], "?"
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++") and path not in OWN:
            text = line[1:]
            found += [f"{path}: {kind}" for pattern, kind in SECRETS if re.search(pattern, text)]
            found += [f"{path}: email address" for m in EMAIL.finditer(text) if not ALLOWED.match(m.group())]
            found += [f"{path}: company name" for word in re.findall(r"[A-Za-z]{4,}", text)
                      if hashlib.sha256(word.lower().encode()).hexdigest() in WORDS]
    return sorted(set(found))


def commit() -> None:
    name, email = config("user.name"), config("user.email")
    if (name, email) != AUTHOR:
        raise Refused(f"Author is {name} <{email}>, must be {AUTHOR[0]} <{AUTHOR[1]}>. "
                      "Run scripts/check.sh once, it sets it up")
    staged = git("diff", "--cached", "--name-only", "--diff-filter=AM").split()
    bad = [path for path in staged if FILES.search(path)]
    if bad:
        raise Refused("These files do not belong in the repo: " + ", ".join(bad))
    found = secrets(git("diff", "--cached", "-U0", "--no-color"))
    if found:
        raise Refused("Looks like a secret or address, the repo is public:\n  " + "\n  ".join(found))


def config(key: str) -> str:
    return subprocess.run(["git", "config", key], cwd=REPO, capture_output=True, text=True).stdout.strip()


# ---------- Push

def push(lines: list[str], quick_check=None) -> None:
    for line in lines:
        local_ref, local, remote_ref, _remote = line.split()
        if remote_ref.startswith("refs/tags/"):
            continue  # tags are snapshots, not branches
        if remote_ref != "refs/heads/main":
            raise Refused(f"Main only, no branches (AGENTS.md). Not {remote_ref}")
        if local == ZERO:
            raise Refused("main is not deleted")
    (quick_check or check)()


def clean_env() -> dict[str, str]:
    """Without GIT_DIR and friends, otherwise check.sh tests work in the real repo instead of their own."""
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def check() -> None:
    if subprocess.run(["bash", "scripts/check.sh"], cwd=REPO, stdout=subprocess.DEVNULL, env=clean_env()).returncode:
        raise Refused("scripts/check.sh is red")


# ---------- CI

def ci(before: str, after: str) -> list[str]:
    """What the hooks would have prevented, for every commit between before and after. Missing hooks show up here."""
    known = before != ZERO and subprocess.run(["git", "cat-file", "-e", f"{before}^{{commit}}"], cwd=REPO,
                                                capture_output=True).returncode == 0
    commits = git("rev-list", "--no-merges", f"{before}..{after}" if known else f"{after}^!").split()
    found = []
    for sha in commits:
        name, email, subject = git("show", "-s", "--format=%an%n%ae%n%s", sha).splitlines()[:3]
        where = f"{sha[:7]} {subject[:50]}"
        if (name, email) != AUTHOR:
            found.append(f"{where}: author {name} <{email}>")
        added = git("show", "--format=", "--name-only", "--diff-filter=A", sha).split()
        found += [f"{where}: {path} does not belong in the repo" for path in added if FILES.search(path)]
        found += [f"{where}: {hit}" for hit in secrets(git("show", "--format=", "-U0", "--no-color", sha))]
    return found


def main(argv: list[str]) -> int:
    try:
        if argv == ["commit"]:
            commit()
        elif argv[:1] == ["push"]:
            push([line for line in sys.stdin.read().splitlines() if line.strip()])
        elif argv[:1] == ["ci"] and len(argv) == 3:
            found = ci(argv[1], argv[2])
            if found:
                raise Refused("These commits break the rules in AGENTS.md (hooks not installed?):\n  "
                              + "\n  ".join(found))
            print("Guard: all commits are fine")
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except Refused as error:
        print(f"GUARD: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
