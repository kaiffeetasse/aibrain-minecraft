#!/bin/bash
# Gate fuer den Nachtbau: nur ein Agent gleichzeitig im Repo.
cd /home/kai/workspace/minecraft-aibrain || exit 1
if python3 scripts/cron_lock.py acquire --ttl 1500; then
  echo "LOCK OK host=$(hostname) pid=$$ $(date '+%H:%M:%S')"
  # F-129: Identitaet protokollieren, damit ein UUID-Wechsel (Inventar "verschwindet") sofort auffaellt.
  python3 scripts/identity_check.py --log 2>&1 | head -1
else
  echo "SKIP: ein anderer Bau-Lauf haelt das Lock ($(python3 scripts/cron_lock.py status 2>/dev/null | tr -d '\n'))"
fi
