#!/bin/bash
# Nacht-Bench: 10 Aufgaben deterministisch messen, nur Fehler melden.
cd /home/kai/workspace/minecraft-aibrain || exit 1
if ! python3 scripts/cron_lock.py acquire --ttl 900 >/dev/null 2>&1; then exit 0; fi
trap 'python3 scripts/cron_lock.py release >/dev/null 2>&1' EXIT

OUT=$(timeout 1500 python3 scripts/bench_tasks.py 2>&1)
cp docs/BENCH.md /tmp/bench_last.md 2>/dev/null
if ! git diff --quiet docs/BENCH.md docs/bench.json 2>/dev/null; then
  git add docs/BENCH.md docs/bench.json
  GIT_AUTHOR_NAME=kaiffeetasse GIT_AUTHOR_EMAIL=qyp@web.de \
  GIT_COMMITTER_NAME=kaiffeetasse GIT_COMMITTER_EMAIL=qyp@web.de \
  git commit -q -m "bench: $(echo "$OUT" | tail -1)" || true
fi
echo "$OUT" | grep -E "FAIL|ERGEBNIS"
echo "REFERENZEN (zuerst lesen): docs/TOOLS.md (50-Tool-Mapping + offene W2/W3-Punkte), docs/PORTAL-SCHRITTE.md (F-176a..g), docs/NEXT-TASK.md (Prioritaet + Verbote), docs/DECISION-GATE.md (Jev/Schwellen), docs/TOOLSTRATEGIE.md (Vertrag + Testpflicht)."
exit 0
