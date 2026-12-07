#!/usr/bin/env bash
# Holt vor jedem automatisierten Lauf den neuesten Stand aus dem Repo.
#
# Warum: Das Stundenlabor (Hermes-Cronjob cbe2160c3223) und andere Automationen
# liefen bisher auf dem Stand, der zufällig lokal lag. Änderungen aus einer
# früheren Sitzung (oder von einem anderen Rechner) fehlten dann, und der Lauf
# "bewies" Verhalten, das im Repo längst gefixt war.
#
# Verhalten:
#   - kein Remote / kein Git-Repo  -> Warnung, Exit 0 (Lauf geht weiter)
#   - --branch main                -> Exit 1, wenn HEAD nicht auf main steht
#   - lokale Änderungen           -> werden gestasht und wiederhergestellt
#   - Pull-Konflikt               -> laute Warnung, Exit 1 (Lauf abbrechen)
#   - Stash-Pop-Konflikt          -> Exit 1 (Lauf abbrechen)
#   - scripts/check.sh --quick rot -> Exit 1 (Code nach dem Merge kaputt)
#
# Aufruf: scripts/sync_repo.sh [--quiet] [--branch main] [--no-check]

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

QUIET=0
BRANCH=""
RUN_CHECK=1
while [ $# -gt 0 ]; do
  case "$1" in
    --quiet) QUIET=1 ;;
    --branch) BRANCH="${2:-}"; shift ;;
    --branch=*) BRANCH="${1#*=}" ;;
    --no-check) RUN_CHECK=0 ;;
    *) echo "[sync] unbekannte Option: $1" >&2; exit 2 ;;
  esac
  shift
done
log() { [ "$QUIET" -eq 1 ] || echo "[sync] $*"; }

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  log "kein Git-Repo — übersprungen"
  exit 0
fi
if ! git remote get-url origin >/dev/null 2>&1; then
  log "kein Remote 'origin' — übersprungen"
  exit 0
fi

# A run on the wrong branch would "prove" code that nobody else has. Measured
# 2026-12-07: `git pull --rebase origin HEAD` pulled the *remote's* default
# branch, so a feature branch was silently rebased onto main.
if [ -n "$BRANCH" ]; then
  current=$(git rev-parse --abbrev-ref HEAD)
  if [ "$current" != "$BRANCH" ]; then
    log "FEHLER: HEAD steht auf '$current', erwartet '$BRANCH' — Lauf abbrechen, nichts ändern"
    exit 1
  fi
fi

before=$(git rev-parse --short HEAD)
if ! git diff --quiet || ! git diff --cached --quiet; then
  log "lokale Änderungen werden gestasht"
  git stash push -u -m "sync_repo $(date -Is)" >/dev/null || { log "Stash fehlgeschlagen"; exit 1; }
  STASHED=1
else
  STASHED=0
fi

# No `origin HEAD`: pull the upstream of the branch we are actually on.
if ! git pull --rebase --autostash --quiet; then
  log "FEHLER: git pull --rebase fehlgeschlagen (Konflikt?) — bitte manuell lösen"
  [ "$STASHED" -eq 1 ] && git stash pop >/dev/null 2>&1 || true
  exit 1
fi
after=$(git rev-parse --short HEAD)

if [ "$STASHED" -eq 1 ]; then
  # A failed stash pop is a conflict in the working tree, exactly like a pull
  # conflict: the tree carries conflict markers and the next build/run would
  # "prove" behaviour from a half-merged file. Measured 2026-12-07 08:04:
  # pop collided with the mac-docker merge, left UU in docs/*.md, WalkTask.java
  # and state/runs.jsonl, and still exited 0 — the hourly lab had to stop and
  # resolve by hand. Exit 1 so the caller aborts instead of building that tree.
  if ! git stash pop >/dev/null 2>&1; then
    log "FEHLER: Stash-Konflikt (unmerged files) — Lauf abbrechen, Konflikt manuell lösen:"
    git diff --name-only --diff-filter=U | sed 's/^/[sync]   /'
    exit 1
  fi
fi

# The merge itself can be textually clean and still break the Python code
# (4a5c066 lost `import os`; lab.py then died with NameError before its first
# scenario step). CI would catch that later; the lab must not start on it.
if [ "$RUN_CHECK" -eq 1 ]; then
  if ! scripts/check.sh --quick >/tmp/aibrain-check.log 2>&1; then
    log "FEHLER: scripts/check.sh --quick rot nach dem Pull — Lauf abbrechen:"
    sed 's/^/[sync]   /' /tmp/aibrain-check.log
    exit 1
  fi
fi

log "HEAD $before -> $after"
exit 0
