#!/usr/bin/env bash
# Hält den Device-Code-Login frisch (F-048): ms_login.py --watch gibt nach Ablauf
# des 15-Minuten-Fensters selbst einen neuen Code aus, der jeweils gültige steht in
# state/login-code.json. Zweiter Aufruf startet keinen zweiten Watcher.
#
#   scripts/login_watch.sh              # startet/zeigt den Wächter (Laufzeit 12 h, in der Unit)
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

# F-097: dauerhafte Datei-Unit (~/.config/systemd/user/mclogin-watch.service,
# enabled, Restart=always) statt `systemd-run` — eine transiente Unit überlebte
# weder Absturz noch Reboot noch ein Aufräumen von /run/user. Die Unit liegt im
# Repo (scripts/systemd/) und wird hier installiert, falls sie fehlt — das passiert
# VOR der „läuft schon"-Abkürzung, sonst bleibt eine laufende, aber dateilose
# (transiente) Unit für immer un-installiert.
UNIT_DIR="$HOME/.config/systemd/user"
if [ ! -f "$UNIT_DIR/mclogin-watch.service" ]; then
  mkdir -p "$UNIT_DIR"
  cp "$PWD/scripts/systemd/mclogin-watch.service" "$UNIT_DIR/" || exit 1
  systemctl --user daemon-reload || exit 1
  systemctl --user enable mclogin-watch.service || exit 1
  echo "login_watch: Unit installiert + enabled ($UNIT_DIR/mclogin-watch.service)"
fi

if systemctl --user is-active --quiet mclogin-watch.service; then
  echo "login_watch: läuft schon — Code $(show_code)"
  exit 0
fi

systemctl --user start mclogin-watch.service || exit 1

sleep 3
if systemctl --user is-active --quiet mclogin-watch.service; then
  echo "login_watch: gestartet — Code $(show_code)"
else
  echo "login_watch: FEHLER, Unit nicht aktiv" >&2
  exit 1
fi
