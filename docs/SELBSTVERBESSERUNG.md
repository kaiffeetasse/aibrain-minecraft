# Selbstverbesserung via Cron (aibrain-bench, Job 361abe754d5c)

Jeder Lauf alle 2 h besteht aus zwei Teilen:

1. **Deterministisch, 0 Tokens** — `aibrain_bench.sh` (Kopie in `ops/`) holt den Cross-Job-Lock
   (`scripts/cron_lock.py`, TTL 900 s), startet `scripts/bench_tasks.py` (13 Aufgaben:
   Zustand, Sand, Holz, Bretter, Stöcke, Werkbank, Fackeln, Pflanzen, Brot, Kiste,
   Hausweg, Wand, Stollen), committet `docs/BENCH.md` + `docs/bench.json` und gibt nur
   `FAIL …`-Zeilen plus `ERGEBNIS x/13` aus. Diese Ausgabe wird als Kontext in den Agenten-Prompt
   injiziert.
2. **Agent, sparsam** — nimmt GENAU EINE FAIL-Aufgabe, reproduziert sie mit
   `bench_tasks.py --only <n>`, findet die Ursache mit echten Beobachtungen (Client-HTTP
   `127.0.0.1:18799`, `logs/latest.log`, `scripts/toolbox.py`, `connector/mod/...`), fixt
   generisch, baut/startet den Client bei Java-Änderungen neu, verifiziert mit `--only <n>`
   und einem vollen Lauf, committet + pusht als `kaiffeetasse <qyp@web.de>`.
   Regeln: Test nie aufweichen, nichts fälschen, keine Spiel-Cheats, max ~25 Tool-Calls,
   Lock immer freigeben. Bei 13/13 antwortet er nur „alle gruen". Nach 2 erfolglosen
   Versuchen: Änderungen zurücknehmen und ehrlich melden, was blockiert.

Der Job hat `continuity=true` (sieht den letzten eigenen Bericht) und Toolsets
`terminal,file`; das Modell folgt dem Hauptmodell (kein Pin).
