#!/usr/bin/env bash
# Local gate before a push or a lab run — the same class of checks CI runs (OPS-2).
#
# Why: two textually clean merges once produced lab.py:413 F821 (a missing
# `import os`) and the hourly lab started a run on broken code; every run after
# that ended in NameError before the first scenario step. ruff catches that in
# under a second — if somebody runs it before the run.
#
# Usage:
#   scripts/check.sh --quick   # ruff + python unit tests, no Gradle (< 30 s)
#   scripts/check.sh           # + ./gradlew build
#
# Exit 1 on the first failing stage, but all stages run so one call shows
# everything that is broken.

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

QUICK=0
[ "${1:-}" = "--quick" ] && QUICK=1

fail=0

# ruff is installed as a user tool on the lab machine; cron often has no
# ~/.local/bin in PATH.
if command -v ruff >/dev/null 2>&1; then
  RUFF="ruff"
elif [ -x "$HOME/.local/bin/ruff" ]; then
  RUFF="$HOME/.local/bin/ruff"
else
  echo "[check] FEHLER: ruff fehlt (uv tool install ruff)" >&2
  RUFF=""
  fail=1
fi
if [ -n "$RUFF" ]; then
  echo "[check] $("$RUFF" --version) · ruff check --select F scripts/ body/lab/"
  # Only the F rules (F821 undefined name, F401 unused import, F811 redefinition):
  # that is the class of the original breakage. The repo has no ruff config, so
  # the bare default set would flag 48 pre-existing style nits and turn the gate
  # into noise; style can be enabled once OPS-2 wires CI.
  "$RUFF" check --select F scripts/ body/lab/ || fail=1
fi

echo "[check] python unit tests (scripts/test_*.py)"
python3 -m unittest discover -s scripts -p 'test_*.py' || fail=1
python3 -m unittest discover -s body/lab -p 'test_*.py' || fail=1

# Some tests are plain assert scripts without unittest cases (toolbox, mcdo, ...).
# `unittest discover` imports them and runs nothing, so run them directly.
echo "[check] python script tests (test_*.py ohne unittest)"
for t in $(grep -L "unittest" scripts/test_*.py); do
  python3 "$t" || { echo "[check] FEHLER: $t" >&2; fail=1; }
done

if [ "$QUICK" -eq 0 ]; then
  echo "[check] branch guard (nur Hinweis, blockiert nicht)"
  python3 scripts/branch_guard.py report \
    || echo "[check] Hinweis: Branch ist stale — vor der Arbeit 'python3 scripts/branch_guard.py sync'"
fi

if [ "$QUICK" -eq 0 ]; then
  echo "[check] gradle build"
  ./gradlew build -q || fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "[check] FEHLER — nicht pushen, keinen Lauf starten" >&2
  exit 1
fi
echo "[check] OK"
