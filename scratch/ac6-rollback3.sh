#!/usr/bin/env bash
# AC6 Teil 3: 26.3-Dateien als root in data/ schreiben und starten.
set -euo pipefail
cd "$HOME/aibrain-mc"
echo "RESTORE_START $(date -Iseconds)"
docker run --rm -v "$HOME/aibrain-mc/data:/data" -v "$HOME/aibrain-mc/backups:/bk:ro" alpine sh -c '
  set -e
  cp /bk/server-26.3-20261209-0938.jar   /data/server.jar
  cp /bk/fabric-api-26.3-20261209-0938.jar /data/mods/fabric-api.jar
  cp /bk/aibrain-26.3-20261209-0936.jar  /data/mods/aibrain.jar
  rm -rf /data/world /data/libraries
  tar xzf /bk/world-20261209-0936.tgz -C /data
  tar xzf /bk/libraries-26.3-20261209-0938.tgz -C /data
  echo 26.3 > /data/.mc-version
  ls -la /data/world/level.dat /data/server.jar
'
echo "RESTORED     $(date -Iseconds)"
docker start aibrain-mc >/dev/null
for i in $(seq 1 180); do
  if docker logs --since 10m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
echo "DONE_SEEN    $(date -Iseconds)"
docker logs --since 10m aibrain-mc 2>&1 | grep -E 'Done \(|Preparing level|Unsupported|Exception|incompatible|Loading Minecraft|version' | tail -8 || true
