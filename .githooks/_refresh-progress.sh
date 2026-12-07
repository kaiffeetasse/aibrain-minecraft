#!/usr/bin/env bash
# Regenerate docs/PROGRESS.md from state/runs.jsonl after a merge/rebase.
#
# Why: PROGRESS.md is generated. A union merge can briefly hold both sides'
# header lines; the regeneration makes the file byte-equal to what the merged
# runs.jsonl produces, so nobody edits it by hand (OPS-6 step 3, AC3).
#
# Always regenerating (instead of diffing HEAD@{1}) is deliberate: it is
# idempotent — same runs.jsonl, same bytes — costs ~100 ms, and also covers
# rebases where the reflog comparison is unreliable.
set -uo pipefail
root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0
[ -f state/runs.jsonl ] || exit 0

if ! python3 scripts/lab.py --status >/dev/null 2>&1; then
  echo "[hook] lab.py --status fehlgeschlagen — PROGRESS.md ist evtl. veraltet" >&2
fi

if command -v ruff >/dev/null 2>&1; then
  RUFF=$(command -v ruff)
elif [ -x "$HOME/.local/bin/ruff" ]; then
  RUFF="$HOME/.local/bin/ruff"
else
  RUFF=""
fi
if [ -n "$RUFF" ] && ! "$RUFF" check --select F scripts/ >/dev/null 2>&1; then
  echo "[hook] ruff findet Fehler – vor dem Push beheben (scripts/check.sh --quick)" >&2
fi
exit 0
