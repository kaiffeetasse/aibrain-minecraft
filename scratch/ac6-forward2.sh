#!/usr/bin/env bash
# AC6 Teil 5: sauberer Vorwaerts-Roll auf 26.4 (Container war noch mit 26.3-JVM
# gelaufen, waehrend die Dateien schon 26.4 waren -> alles neu aus dem 22:50-Backup).
set -euo pipefail
cd "$HOME/aibrain-mc"
BN="ac6-20261210-224940"
echo "FORWARD2_START $(date -Iseconds)"
docker run --rm -v "$HOME/aibrain-mc/data:/data" -v "$HOME/aibrain-mc/backups:/bk:ro" alpine sh -c "
  set -e
  cp /bk/$BN/server-264.jar     /data/server.jar
  cp /bk/$BN/aibrain-264.jar    /data/mods/aibrain.jar
  cp /bk/$BN/fabric-api-264.jar /data/mods/fabric-api.jar
  rm -rf /data/world /data/libraries
  tar xzf /bk/$BN/world-264.tgz -C /data
  tar xzf /bk/$BN/libraries-264.tgz -C /data
  echo 26.4 > /data/.mc-version
"
echo "RESTORED $(date -Iseconds)"
docker start aibrain-mc >/dev/null
echo "STARTED  $(date -Iseconds)"
for i in $(seq 1 240); do
  if docker logs --since 2m aibrain-mc 2>&1 | grep -q 'Loading Minecraft 26.4'; then break; fi
  sleep 1
done
for i in $(seq 1 240); do
  if docker logs --since 2m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
echo "DONE_SEEN $(date -Iseconds)"
docker logs --tail 25 aibrain-mc 2>&1 | grep -E 'Loading Minecraft|Done \(|Preparing level|Unsupported|Exception|failed' | tail -6
