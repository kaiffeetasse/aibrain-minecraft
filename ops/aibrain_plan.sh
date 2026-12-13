#!/bin/bash
# Deterministischer Bau-Lauf: fuehrt den aktuellen Plan aus, KEIN LLM, 0 Tokens.
cd /home/kai/workspace/minecraft-aibrain || exit 1
PLAN="${AIBRAIN_PLAN:-plans/e1a_flint_iron.json}"
if ! python3 scripts/cron_lock.py acquire --ttl 1200 >/dev/null 2>&1; then
  exit 0   # anderer Lauf aktiv -> still bleiben
fi
trap 'python3 scripts/cron_lock.py release >/dev/null 2>&1' EXIT
OUT=$(timeout 900 python3 scripts/mcdo.py run "$PLAN" 2>&1)
RC=$?
if [ $RC -ne 0 ]; then
  echo "Plan $PLAN: Schritt fehlgeschlagen"
  echo "$OUT" | tail -3
  tail -2 /tmp/mcdo.jsonl
fi
exit 0
