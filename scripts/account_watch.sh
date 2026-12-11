#!/usr/bin/env bash
# F-048: Client automatisch starten, sobald ein frischer Account-Token vorliegt.
#
# Auslöser: aibrain-client-account.path (systemd, PathModified auf
# ~/.secrets/aibrain-account.json). Damit reicht nach dem Device-Code-Login
# (`ms_login.py`) das Schreiben der Datei — kein `sudo systemctl restart` mehr.
#
# Regeln:
#  * Läuft der Dienst (active/activating), wird NICHTS getan — kein Neustart im
#    Betrieb (F-016: ein Restart wirkt für Zuschauer wie ein Teleport).
#  * Ist der Token weiterhin ungültig, wird NICHT gestartet (sonst Exit-3-Pingpong
#    im Takt des Dateischreibens). Der Grund steht im Journal.
set -u

ACCOUNT="${ACCOUNT_FILE:-/home/kai/.secrets/aibrain-account.json}"
REPO="${REPO_DIR:-/home/kai/workspace/minecraft-aibrain}"
UNIT="aibrain-client.service"

log() { echo "account_watch: $*"; }

state=$(systemctl is-active "$UNIT" 2>/dev/null || true)
case "$state" in
  active|activating|reloading)
    log "Dienst ist $state — kein Eingriff (Betrieb nicht unterbrechen)."
    exit 0
    ;;
esac

if [ ! -f "$ACCOUNT" ]; then
  log "Account-Datei $ACCOUNT fehlt — nichts zu tun."
  exit 0
fi

cd "$REPO" || { log "Repo $REPO fehlt — Abbruch."; exit 1; }

check_out=$(python3 scripts/mc_token.py --check --account-file "$ACCOUNT" 2>&1)
check_rc=$?
if [ "$check_rc" -ne 0 ]; then
  log "Token weiterhin ungültig — Client bleibt aus. ($(echo "$check_out" | tail -1))"
  exit 0
fi

log "Token gültig ($(stat -c '%y' "$ACCOUNT" | cut -d. -f1)) — starte $UNIT."
systemctl reset-failed "$UNIT" 2>/dev/null || true
systemctl start "$UNIT"
