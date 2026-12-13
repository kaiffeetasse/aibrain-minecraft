#!/usr/bin/env bash
# safe_restart.sh — Dienst nur im Leerlauf neu starten und den Positionssprung belegen (F-016/F-017).
#
#   scripts/safe_restart.sh --reason "jar deploy"            # wartet bis path=0 & detail=idle, startet neu
#   scripts/safe_restart.sh --reason test --dry-run          # nur Entscheidung, kein Neustart
#   scripts/safe_restart.sh --state-url http://127.0.0.1:9/state ...
#
# Exit 0 = Neustart ausgeführt (oder --dry-run: würde ausführen)
# Exit 3 = Bot ist beschäftigt / Zustand nicht lesbar -> NICHT neu gestartet
set -u

STATE_URL="http://127.0.0.1:18799/state"
REASON="manuell"
WAIT_S=120
DRY_RUN=0
RESTART_CMD="sudo systemctl restart aibrain-client"
LOG_FILE="$(cd "$(dirname "$0")/.." && pwd)/state/restart.jsonl"

while [ $# -gt 0 ]; do
  case "$1" in
    --reason) REASON="$2"; shift 2 ;;
    --state-url) STATE_URL="$2"; shift 2 ;;
    --timeout) WAIT_S="$2"; shift 2 ;;
    --restart-cmd) RESTART_CMD="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "unbekannter Parameter: $1" >&2; exit 2 ;;
  esac
done

state() { curl -s -m 4 "$STATE_URL"; }

# Liest ein Feld aus dem JSON ohne jq.
field() { python3 -c '
import json,sys
try: d=json.load(sys.stdin)
except Exception: print(""); raise SystemExit(0)
v=d.get(sys.argv[1])
print("" if v is None else v)
' "$1"; }

deadline=$(( $(date +%s) + WAIT_S ))
last=""
while :; do
  js="$(state)"
  if [ -z "$js" ]; then
    echo "Zustand nicht lesbar ($STATE_URL) — kein Neustart." >&2
    exit 3
  fi
  ingame="$(printf '%s' "$js" | field inGame)"
  path="$(printf '%s' "$js" | field path)"
  detail="$(printf '%s' "$js" | field detail)"
  pos="$(printf '%s' "$js" | field pos)"
  last="inGame=$ingame path=$path detail=$detail pos=$pos"

  if [ "$ingame" = "False" ]; then
    echo "Bot nicht im Spiel ($detail) — Neustart erlaubt."
    break
  fi
  if [ "$path" = "0" ] && [ "$detail" = "idle" ]; then
    echo "Bot im Leerlauf ($last) — Neustart erlaubt."
    break
  fi
  # Der Mod setzt "idle" nur beim Join; nach jeder Aktion bleibt "stopped", "arrived …" oder
  # "no path to …" stehen. path=0 plus einer dieser Zustände heißt: kein Pfad, keine Aufgabe (F-030).
  case "$detail" in
    stopped|arrived*|no\ path*|closed*)
      if [ "$path" = "0" ]; then
        echo "Bot im Leerlauf ($last) — Neustart erlaubt."
        break
      fi
      ;;
  esac
  if [ "$(date +%s)" -ge "$deadline" ]; then
    echo "Bot beschäftigt nach ${WAIT_S}s ($last) — NICHT neu gestartet." >&2
    exit 3
  fi
  sleep 2
done

if [ "$DRY_RUN" = "1" ]; then
  echo "dry-run: würde '$RESTART_CMD' ausführen (Grund: $REASON), vorher $last"
  exit 0
fi

python3 - "$LOG_FILE" "$REASON" "$last" <<'PY'
import json, sys, datetime
path, reason, before = sys.argv[1:4]
with open(path, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"type": "restart", "reason": reason, "before": before,
                         "ts": datetime.datetime.now().isoformat(timespec="milliseconds")},
                        ensure_ascii=False) + "\n")
PY

$RESTART_CMD
rc=$?
[ $rc -ne 0 ] && { echo "Neustart fehlgeschlagen (rc=$rc)" >&2; exit $rc; }

# Auf Wiederverbindung warten und Position nachher festhalten.
deadline=$(( $(date +%s) + WAIT_S ))
after=""
while [ "$(date +%s)" -lt "$deadline" ]; do
  js="$(state)"
  if [ -n "$js" ] && [ "$(printf '%s' "$js" | field inGame)" = "True" ]; then
    after="pos=$(printf '%s' "$js" | field pos)"; break
  fi
  sleep 2
done

python3 - "$LOG_FILE" "$after" <<'PY'
import json, sys, datetime
path, after = sys.argv[1:3]
with open(path, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"type": "restart_done", "after": after or "nicht im Spiel",
                         "ts": datetime.datetime.now().isoformat(timespec="milliseconds")},
                        ensure_ascii=False) + "\n")
PY
echo "Neustart fertig: $after"
