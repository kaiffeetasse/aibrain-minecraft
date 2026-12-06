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
#   - lokale Änderungen           -> werden gestasht und wiederhergestellt
#   - Pull-Konflikt               -> laute Warnung, Exit 1 (Lauf abbrechen)
#
# Aufruf: scripts/sync_repo.sh [--quiet]

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
QUIET=0
[ "${1:-}" = "--quiet" ] && QUIET=1
log() { [ "$QUIET" -eq 1 ] || echo "[sync] $*"; }

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  log "kein Git-Repo — übersprungen"
  exit 0
fi
if ! git remote get-url origin >/dev/null 2>&1; then
  log "kein Remote 'origin' — übersprungen"
  exit 0
fi

before=$(git rev-parse --short HEAD)
if ! git diff --quiet || ! git diff --cached --quiet; then
  log "lokale Änderungen werden gestasht"
  git stash push -u -m "sync_repo $(date -Is)" >/dev/null || { log "Stash fehlgeschlagen"; exit 1; }
  STASHED=1
else
  STASHED=0
fi

if ! git pull --rebase --autostash --quiet origin HEAD; then
  log "FEHLER: git pull --rebase fehlgeschlagen (Konflikt?) — bitte manuell lösen"
  [ "$STASHED" -eq 1 ] && git stash pop >/dev/null 2>&1 || true
  exit 1
fi
after=$(git rev-parse --short HEAD)

if [ "$STASHED" -eq 1 ]; then
  git stash pop >/dev/null 2>&1 || { log "WARNUNG: Stash konnte nicht sauber zurückgespielt werden"; }
fi
log "HEAD $before -> $after"
exit 0
