#!/usr/bin/env bash
# AC6 Teil 4: 26.4-Stand aus dem 22:50-Backup zurueckspielen (Live wieder hoch).
set -euo pipefail
cd "$HOME/aibrain-mc"
B="backups/ac6-20261210-224940"; BN="ac6-20261210-224940"
echo "FORWARD_START $(date -Iseconds)"
docker run --rm -v "$HOME/aibrain-mc/data:/data" -v "$HOME/aibrain-mc/backups:/bk:ro" alpine sh -c "
  set -e
  cp /bk/$BN/server-264.jar     /data/server.jar
  cp /bk/$BN/aibrain-264.jar    /data/mods/aibrain.jar
  cp /bk/$BN/fabric-api-264.jar /data/mods/fabric-api.jar
  rm -rf /data/world /data/libraries
  tar xzf /bk/$BN/world-264.tgz -C /data
  tar xzf /bk/$BN/libraries-264.tgz -C /data
  echo 26.4 > /data/.mc-version
  ls -la /data/world/level.dat
"
echo "RESTORED     $(date -Iseconds)"
docker start aibrain-mc >/dev/null
for i in $(seq 1 240); do
  if docker logs --since 10m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
echo "DONE_SEEN    $(date -Iseconds)"
docker logs --since 10m aibrain-mc 2>&1 | grep -E 'Done \(|Loading Minecraft|Unsupported|Exception|Upgrading|level' | tail -8 || true
