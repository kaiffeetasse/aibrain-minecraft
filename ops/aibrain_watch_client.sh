#!/bin/bash
# 1) Client am Leben halten  2) Einzahl: genau ein Client, kein lokaler Server.
OUT=$(/usr/bin/python3 /home/kai/workspace/minecraft-aibrain/scripts/watch_client.py 2>&1)
[ -n "$OUT" ] && echo "$OUT"

STRAY=""
for p in $(ps -eo pid=,comm=,args= | awk '$2=="java" && /KnotClient/ {print $1}'); do
  if ! grep -q "aibrain-client.service" /proc/$p/cgroup 2>/dev/null; then STRAY="$STRAY $p"; fi
done
if [ -n "$STRAY" ]; then
  kill -9 $STRAY 2>/dev/null
  echo "Doppelter Client beendet:$STRAY (Dienst-Client bleibt)"
fi

LOCAL_SRV=$(ps -eo pid=,comm=,args= | awk '$2=="java" && /fabric-server/ {print $1}')
if [ -n "$LOCAL_SRV" ]; then
  kill -9 $LOCAL_SRV 2>/dev/null
  echo "Lokaler Minecraft-Server beendet (erlaubt ist nur mc.kai.gg):$LOCAL_SRV"
fi
