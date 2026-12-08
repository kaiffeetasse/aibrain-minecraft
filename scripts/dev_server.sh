#!/usr/bin/env bash
# Local dev server helper for the TOK-2/live-test loop.
#
#   bash scripts/dev_server.sh restart   # stop, copy the built jar, start, wait for RCON
#   bash scripts/dev_server.sh status
#
# The server is started detached (setsid) so it survives the shell that started
# it; stopping always goes through RCON so the world is saved.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_DIR="$ROOT/testserver-survival"
JAR="$ROOT/build/libs/aibrain-0.1.0.jar"
JAVA="${JAVA_HOME:-$HOME/.local/jdk-25}/bin/java"
ENV_FILE="$HOME/.hermes/.env"

rcon() {
	python3 - "$@" <<'PY'
import sys
sys.path.insert(0, "scripts")
import lab
print(lab.cmd(" ".join(sys.argv[1:]))[:400])
PY
}

stop() {
	if python3 -c "import sys; sys.path.insert(0,'scripts'); import lab; raise SystemExit(0 if lab.online() else 1)"; then
		stop_out=$(rcon stop || true)
		echo "stop: $stop_out"
		for _ in $(seq 1 40); do
			sleep 2
			if ! python3 -c "import sys; sys.path.insert(0,'scripts'); import lab; raise SystemExit(0 if lab.online() else 1)"; then
				echo "server down"
				return 0
			fi
		done
		echo "server did not stop within 80 s" >&2
		return 1
	fi
	echo "server already down"
}

start() {
	if [[ ! -f "$JAR" ]]; then
		echo "missing $JAR — run ./gradlew build first" >&2
		return 1
	fi
	cp "$JAR" "$SERVER_DIR/mods/aibrain.jar"
	(
		cd "$SERVER_DIR"
		set -a
		# shellcheck disable=SC1090
		. "$ENV_FILE"
		set +a
		setsid "$JAVA" -Xms1G -Xmx2G -jar fabric-server-launch.jar nogui \
			>> logs/console.out 2>&1 < /dev/null &
		echo "$!" > /tmp/aibrain-server.pid
	)
	echo "starting server (pid $(cat /tmp/aibrain-server.pid))"
	waited=0
	for _ in $(seq 1 60); do
		sleep 3
		waited=$((waited + 3))
		if python3 -c "import sys; sys.path.insert(0,'scripts'); import lab; raise SystemExit(0 if lab.online() else 1)"; then
			echo "RCON online after ${waited} s"
			return 0
		fi
	done
	echo "server did not answer on RCON within 180 s" >&2
	return 1
}

case "${1:-status}" in
	stop) stop ;;
	start) start ;;
	restart) stop && start ;;
	status)
		python3 - <<'PY'
import sys
sys.path.insert(0, "scripts")
import lab
print("online:", lab.online())
print(lab.cmd("list")[:200])
PY
		;;
	*)
		echo "usage: $0 {restart|start|stop|status}" >&2
		exit 2
		;;
esac
