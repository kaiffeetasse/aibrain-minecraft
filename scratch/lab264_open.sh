#!/usr/bin/env bash
# OPS-8 AC5: re-run the three open lab scenarios on the 26.4 lab server (t264).
set -u
cd /home/kai/workspace/minecraft-aibrain || exit 1
export AIBRAIN_SERVER_DIR=/home/kai/workspace/minecraft-aibrain/testserver-264
export AIBRAIN_RCON_PORT=25577
LOG=scratch/lab264_open.log
echo "=== start $(date -Is) pid $$ ===" >> "$LOG"
for id in bow-from-spider charcoal-torch farm-wheat; do
  echo "--- $(date -Is) START $id ---" >> "$LOG"
  timeout 900 python3 scripts/lab.py --id "$id" >> "$LOG" 2>&1
  echo "--- $(date -Is) END $id rc=$? ---" >> "$LOG"
done
echo "=== done $(date -Is) ===" >> "$LOG"
