#!/usr/bin/env bash
# Ehemals: docs/PROGRESS.md nach Merge/Rebase neu erzeugen.
# docs/PROGRESS.md wurde am 15.12.2026 geloescht (Doku = docs/ROADMAP.md +
# docs/HANDBUCH.md; Fortschritt steht in state/runs.jsonl, `scripts/lab.py
# --status` gibt ihn aus, ohne eine Datei anzulegen). Uebrig bleibt der
# schnelle ruff-Hinweis fuer die Skripte.
set -uo pipefail
root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0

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
