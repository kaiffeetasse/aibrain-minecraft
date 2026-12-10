#!/usr/bin/env bash
# AC6 Rollback-Messung: mc.kai.gg von 26.4 auf 26.3 (Jars + Welt-Snapshot 09:37).
set -euo pipefail
cd "$HOME/aibrain-mc"
B="backups/ac6-20261210-224940"; BN="ac6-20261210-224940"
T0=$(date +%s)
echo "AC6_START $(date -Iseconds)"
docker stop aibrain-mc >/dev/null
echo "AC6_STOPPED $(date -Iseconds)"
docker run --rm -v "$HOME/aibrain-mc/data:/data" -v "$HOME/aibrain-mc/backups:/bk:ro" alpine sh -c "
  set -e
  cp /bk/server-26.3-20261209-0938.jar     /data/server.jar
  cp /bk/fabric-api-26.3-20261209-0938.jar /data/mods/fabric-api.jar
  cp /bk/aibrain-26.3-20261209-0936.jar    /data/mods/aibrain.jar
  rm -rf /data/world /data/libraries
  tar xzf /bk/world-20261209-0937.tgz -C /data
  tar xzf /bk/libraries-26.3-20261209-0938.tgz -C /data
  echo 26.3 > /data/.mc-version
  ls -la /data/world/level.dat
"
echo "AC6_RESTORED $(date -Iseconds)"
docker start aibrain-mc >/dev/null
for i in $(seq 1 240); do
  if docker logs --since 10m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
T1=$(date +%s)
echo "AC6_DONE $(date -Iseconds) elapsed=$((T1-T0))s"
docker logs --since 10m aibrain-mc 2>&1 | grep -E 'Done \(|Loading Minecraft|Unsupported|Exception|incompatible|version' | tail -6 || true
