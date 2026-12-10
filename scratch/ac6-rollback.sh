#!/usr/bin/env bash
# AC6: Rollback mc.kai.gg auf 26.3 messen (OPS-8). Bricht bei jedem Fehler ab,
# das Backup in $B erlaubt den Vorwaerts-Roll per ac6-forward.sh.
set -euo pipefail
cd "$HOME/aibrain-mc"
B="backups/ac6-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$B"

echo "PHASE1_START $(date -Iseconds)"
docker stop aibrain-mc >/dev/null
echo "STOPPED      $(date -Iseconds)"

# aktuellen 26.4-Stand sichern
tar czf "$B/world-264.tgz" -C data world
cp data/server.jar "$B/server-264.jar"
cp data/mods/aibrain.jar "$B/aibrain-264.jar"
cp data/mods/fabric-api.jar "$B/fabric-api-264.jar"
tar czf "$B/libraries-264.tgz" -C data libraries
echo 26.4 > "$B/mc-version"
echo "BACKED_UP    $(date -Iseconds)"

# 26.3-Stand zurueck
cp backups/server-26.3-20261209-0938.jar data/server.jar
cp backups/fabric-api-26.3-20261209-0938.jar data/mods/fabric-api.jar
cp backups/aibrain-26.3-20261209-0936.jar data/mods/aibrain.jar
rm -rf data/libraries && tar xzf backups/libraries-26.3-20261209-0938.tgz -C data
rm -rf data/world     && tar xzf backups/world-20261209-0936.tgz -C data
echo 26.3 > data/.mc-version
echo "RESTORED     $(date -Iseconds)"

docker start aibrain-mc >/dev/null
for i in $(seq 1 180); do
  if docker logs --since 10m aibrain-mc 2>&1 | grep -q 'Done ('; then break; fi
  sleep 1
done
echo "DONE_SEEN    $(date -Iseconds)"
docker logs --since 10m aibrain-mc 2>&1 | grep -E 'Done \(|Preparing level|Unsupported|Exception|incompatible' | tail -5 || true
echo "BACKUP_DIR $B"
