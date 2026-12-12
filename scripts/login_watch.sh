#!/usr/bin/env bash
# Hält den Device-Code-Login frisch (F-048): ms_login.py --watch gibt nach Ablauf
# des 15-Minuten-Fensters selbst einen neuen Code aus, der jeweils gültige steht in
# state/login-code.json. Zweiter Aufruf startet keinen zweiten Watcher.
#
#   scripts/login_watch.sh [Stunden]     # Default 12 h
#
# Beweis: systemctl --user is-active mclogin-watch + die Code-Zeile im Journal.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

CODE_FILE="state/login-code.json"

show_code() {
  python3 - "$CODE_FILE" <<'PY' 2>/dev/null || echo "(keine Code-Datei)"
import json, sys, time
data = json.load(open(sys.argv[1]))
print(f"{data['user_code']} · {data['verification_uri']} · gültig bis "
      f"{time.strftime('%H:%M:%S', time.localtime(data['expires_at']))} (Versuch {data['attempt']})")
PY
}

if systemctl --user is-active --quiet mclogin-watch.service; then
  echo "login_watch: läuft schon — Code $(show_code)"
  exit 0
fi

systemd-run --user --collect --unit=mclogin-watch \
  --working-directory="$PWD" --setenv=PYTHONUNBUFFERED=1 \
  "$HOME/.local/venvs/mclogin/bin/python" "$PWD/scripts/ms_login.py" --watch --hours "${1:-12}" || exit 1

sleep 3
if systemctl --user is-active --quiet mclogin-watch.service; then
  echo "login_watch: gestartet — Code $(show_code)"
else
  echo "login_watch: FEHLER, Unit nicht aktiv" >&2
  exit 1
fi
