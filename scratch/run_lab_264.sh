#!/usr/bin/env bash
# Detached OPS-8 lab driver: run the 11 core scenarios on the MC 26.4 test
# server (t264) one after another and log every result. Survives the cron turn
# via setsid. Re-runnable: scenarios that already passed on 26.4 are skipped
# only by explicit id list; this always re-runs the requested set so the newest
# run decides the verdict.
set -u
cd /home/kai/workspace/aibrain-264 || exit 1
LOG=state/lab264_runner.log
echo "=== runner start $(date -Is) pid $$ ===" >> "$LOG"
IDS=(
  wooden-pickaxe-stone
  torch-light
  furnace-smelt
  shelter-night
  kill-zombie-drops
  fish-with-rod
  farm-wheat
  bread-from-wheat
  charcoal-torch
  bow-from-spider
)
for id in "${IDS[@]}"; do
  echo "--- $(date -Is) START $id ---" >> "$LOG"
  timeout 2700 python3 scripts/lab.py --id "$id" >> "$LOG" 2>&1
  rc=$?
  echo "--- $(date -Is) END $id rc=$rc ---" >> "$LOG"
done
python3 scripts/lab.py --status >> "$LOG" 2>&1
echo "=== runner done $(date -Is) ===" >> "$LOG"
