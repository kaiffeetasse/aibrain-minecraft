#!/usr/bin/env bash
# Start the headless connector client and join a server.
# usage: connector_up.sh <host:port> [username] [api-port]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SERVER="${1:?usage: connector_up.sh <host:port> [username] [api-port]}"
USERNAME="${2:-headlessbot}"
API_PORT="${3:-8899}"

if ! xdpyinfo -display :99 >/dev/null 2>&1; then
	Xvfb :99 -screen 0 1280x720x24 -nolisten tcp >"$ROOT/connector/xvfb.log" 2>&1 &
	sleep 2
fi

mkdir -p "$ROOT/connector/client/mods"
cp -f "$ROOT/connector/mod/build/libs/aibrain-connector-0.1.0.jar" "$ROOT/connector/client/mods/"
if [ ! -f "$ROOT/connector/client/mods/fabric-api.jar" ]; then
	curl -sL -o "$ROOT/connector/client/mods/fabric-api.jar" \
		"https://cdn.modrinth.com/data/P7dR8mSH/versions/nhe4QKNC/fabric-api-0.169.0%2B26.3.jar"
fi

echo "joining $SERVER as $USERNAME (control API on 127.0.0.1:$API_PORT)"
exec python3 "$ROOT/scripts/launch_fabric.py" --server "$SERVER" --username "$USERNAME" --port "$API_PORT"
