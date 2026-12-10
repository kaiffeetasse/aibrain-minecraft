#!/usr/bin/env bash
# AC6 Rollback-Teil 2: Welt/Jars als root im Container sichern, dann 26.3 zurueck.
set -euo pipefail
cd "$HOME/aibrain-mc"
B="$(ls -d backups/ac6-* | tail -1)"
BN="$(basename "$B")"
echo "PHASE1_START $(date -Iseconds)  ($B)"

docker ps --filter name=aibrain-mc --format '{{.Names}} {{.Status}}'
# vollstaendiges Backup des 26.4-Stands (Welt gehoert teils root -> im Container)
docker run --rm -v "$HOME/aibrain-mc/data:/data:ro" -v "$HOME/aibrain-mc/backups:/bk" alpine \
  sh -c "rm -f /bk/$BN/world-264.tgz && tar czf /bk/$BN/world-264.tgz -C /data world"
cp data/server.jar "$B/server-264.jar"
cp data/mods/aibrain.jar "$B/aibrain-264.jar"
cp data/mods/fabric-api.jar "$B/fabric-api-264.jar"
docker run --rm -v "$HOME/aibrain-mc/data:/data:ro" -v "$HOME/aibrain-mc/backups:/bk" alpine \
  sh -c "rm -f /bk/$BN/libraries-264.tgz && tar czf /bk/$BN/libraries-264.tgz -C /data libraries"
ls -la "$B"
echo "BACKED_UP    $(date -Iseconds)"

# 26.3-Stand zurueck (Welt/libraries loeschen im Container)
docker run --rm -v "$HOME/aibrain-mc/data:/data" alpine sh -c 'rm -rf /data/world /data/libraries'
cp backups/server-26.3-20261209-0938.jar data/server.jar
cp backups/fabric-api-26.3-20261209-0938.jar data/mods/fabric-api.jar
cp backups/aibrain-26.3-20261209-0936.jar data/mods/aibrain.jar
docker run --rm -v "$HOME/aibrain-mc/data:/data" -v "$HOME/aibrain-mc/backups:/bk:ro" alpine \
  sh -c 'tar xzf /bk/world-20261209-0936.tgz -C /data && tar xzf /bk/libraries-26.3-20261209-0938.tgz -C /data'
echo 26.3 > data/.mc-version
echo "RESTORED     $(date -Iseconds)"

docker start aibrain-mc >/dev/null
for i in $(seq 1 180); do
  if docker logs --since 10m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
echo "DONE_SEEN    $(date -Iseconds)"
docker logs --since 10m aibrain-mc 2>&1 | grep -E 'Done \(|Preparing level|Unsupported|Exception|incompatible|Loading Minecraft' | tail -6 || true
