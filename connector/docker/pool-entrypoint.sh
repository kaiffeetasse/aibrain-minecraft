#!/usr/bin/env bash
# Pool entrypoint (WEB-1): one Xvfb + one manager, the manager starts up to
# MANAGER_MAX_CLIENTS headless clients on its own ports.
# Env: MANAGER_TOKEN (required), CONNECTOR_ROOT, MANAGER_MAX_CLIENTS, ...
set -euo pipefail
root="${CONNECTOR_ROOT:-/connector}"
# `docker compose restart` keeps /tmp: a stale lock from the previous run makes
# Xvfb exit at once and SDL then fails with "No available video device".
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
Xvfb :99 -screen 0 1280x720x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
for _ in $(seq 1 50); do [ -S /tmp/.X11-unix/X99 ] && break; sleep 0.1; done
[ -S /tmp/.X11-unix/X99 ] || { echo "Xvfb did not start:" >&2; cat /tmp/xvfb.log >&2; exit 1; }
if [ ! -s "$root/versions/26.3/26.3.jar" ] || [ ! -d "$root/assets/objects" ]; then
  python3 /app/scripts/connector_spike.py --version 26.3 --out "$root"
fi
python3 /app/scripts/connector_setup.py --root "$root" --mod-jar /opt/aibrain-connector-0.1.0.jar
opts="$root/client/options.txt"
touch "$opts"
for kv in pauseOnLostFocus:false onboardAccessibility:false narrator:0 renderDistance:6 maxFps:30; do
  grep -q "^${kv%%:*}:" "$opts" || echo "$kv" >> "$opts"
done
exec python3 /app/scripts/client_manager.py \
  --bind 0.0.0.0 --port "${MANAGER_PORT:-18790}" \
  --port-range "${MANAGER_PORT_RANGE:-18800-18809}" \
  --max-clients "${MANAGER_MAX_CLIENTS:-2}" \
  --root "$root" --display ":99"
