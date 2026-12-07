# OPS-5 · Öffentliche Bestenliste: Labor-Ergebnisse je LLM

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P2 |
| **Horizont** | H2 (VISION §7: „Bestenliste" ist Teil von H2) |
| **Aufwand** | XL – aufgeteilt in OPS-5a Datenmodell + Mehrmodell-Läufe (M), OPS-5b Export + Veröffentlichung (S), OPS-5c Web-Seite (M) |
| **Abhängig von** | OPS-1 (gleiche Startwelt für alle Modelle), OPS-4 (Key-Prüfung je Modell), OPS-6 (Daten nicht auf `main` konfliktträchtig schreiben); AI-Epic: Token-Zählung je Aufgabe und Modell-/Anbieterwahl (?); WEB-Epic: Seitenlayout und Deployment der Web-Konsole (?) |
| **Quelle** | VISION §6 „Öffentliche Bestenliste", VISION „Getroffene Entscheidungen → Extras", VISION §5 „Kosten pro Aufgabe messen"; TODO P2 „Kosten" |
| **Status** | offen |

## User Story
Als Besucher der Website möchte ich sehen, welches Sprachmodell welche Minecraft-Aufgabe schafft, wie schnell und zu welchen Kosten, jeweils unabhängig per RCON/NBT geprüft, damit ich Modelle vergleichen kann und dem Projekt vertraue.

## Ausgangslage (Ist-Zustand)
- **Ein Modell, keine Modellangabe:** `AIBrainConfig` hat `DEFAULT_MODEL = "deepseek-chat"`, `DEFAULT_BASE_URL = "https://api.deepseek.com"`; Werte stehen in `config/aibrain.json` → `llm.model`, `llm.baseUrl`, optional `llm.apiKeyEnv`. Die Config wird nur in `AIBrainMod.onInitialize()` geladen (`AIBrainConfig.load()`); ein Modellwechsel braucht einen Neustart.
- **Datensätze ohne Modell, Kosten, Dauer:** `scripts/lab.py::run_scenario()` schreibt `id, ts, passed, checks, agent, inventory, inventory_start, start_inventory_reset, position, start, steps, first_craft_step` (+ `infra`/`invalid`). `survival_test.py::record_run()` zusätzlich `bot`, `commit` nur im Datensatz vom 06:42 (`"commit": "89d4947"`). Kein Feld für Modell, Tokens, Kosten, Dauer.
- **Tokens werden nicht gezählt:** `LlmClient.chat()` gibt das JSON der Antwort zurück; `AgentController` wertet `choices` aus, aber nicht `usage` (`grep usage src/main/java` → nichts).
- **Datenlage:** `state/runs.jsonl` hat 64 Zeilen (Stand 2026-12-07), davon `shelter-night` 24, `kill-zombie-drops` 15, `bow-from-spider` 11, … – alles mit demselben Modell, unterschiedlichen Welten und Commits.
- **Web:** Next.js 16 unter `web/` (`src/app/page.tsx`, `src/app/dashboard/page.tsx`, API-Routen `api/status`, `api/command` über RCON), produktiv als Container `aibrain-web` hinter Traefik (`web/compose.yaml`, Host `aibrain.kai.gg`, Server `152.53.237.118`). Keine öffentliche Ergebnisseite.
- **Fertig-Kriterium laut VISION §6:** „eine öffentliche Seite [vergleicht] mindestens drei Modelle auf denselben Szenarien und [wird] täglich aktualisiert".

## Ziel (Soll-Zustand)
- Jeder Labor-Datensatz enthält Modell, Anbieter, Tokens, Kosten, Dauer, Commit, Welt-Template und Skill-Stand.
- `lab.py` spielt eine **Suite** (feste Szenarioliste) für mehrere Modelle aus einer Modell-Registry, jeweils mit Welt-Reset (OPS-1) und eingefrorenen Skills.
- Ein Export-Skript verdichtet die Datensätze zu `leaderboard.json` (nur veröffentlichbare Felder) und veröffentlicht sie täglich außerhalb von `main`.
- Die Seite `https://aibrain.kai.gg/leaderboard` zeigt Modell × Szenario mit Erfolgsquote, Median-Dauer, Median-Schritten, Kosten pro Lauf und Link zu jedem Beleg.

## Umsetzung
### OPS-5a · Datenmodell und Mehrmodell-Läufe
1. **Token-Zählung im Mod** (Schnittstelle zum AI-Epic): `AgentController` summiert pro Task aus jeder Antwort `usage.prompt_tokens`, `usage.completion_tokens` (falls vorhanden, sonst 0 und Flag `usage_missing`) und `requests`. `aibrain agent` gibt am Ende zusätzlich `| tokens in=<n> out=<n> requests=<n> model=<id>` aus. Wenn das AI-Epic das liefert, hier nur nutzen.
2. **Modell-Registry `config/lab/models.json`** (versioniert, ohne Secrets):
   ```json
   {
     "models": [
       {"id": "deepseek-chat", "label": "DeepSeek V3 (chat)", "baseUrl": "https://api.deepseek.com",
        "model": "deepseek-chat", "apiKeyEnv": "DEEPSEEK_API_KEY",
        "price_usd_per_mtok": {"in": 0.27, "out": 1.10}, "temperature": 0.2}
     ]
   }
   ```
   Preise sind Platzhalter (?) und werden bei der Einrichtung aus der Preisliste des Anbieters übernommen; Datum der Preisangabe als `price_as_of`. Mindestens drei Einträge (Auswahl durch den Projektinhaber, offene Entscheidung).
3. **Suite-Definition `config/lab/suites.json`:** `{"leaderboard-v1": {"scenarios": ["wood-to-sword", "wooden-pickaxe-stone", "shelter-night", "kill-zombie-drops", "torch-light", "furnace-smelt"], "repeat": 3, "world_template": "lab-v1", "skills": "repo", "max_steps": 200}}`. Szenarien werden nicht nachträglich geändert; eine Änderung ergibt `leaderboard-v2`.
4. **`scripts/lab.py` erweitern:**
   - `--model <id>`: vor dem (Neu-)Start schreibt `lab.py` `llm.baseUrl`, `llm.model`, `llm.apiKeyEnv`, `llm.temperature` und `agent.maxSteps` in `SERVER_DIR/config/aibrain.json` (übrige Schlüssel unverändert). Wirksam durch den Neustart aus OPS-1. Docker: die genannte `apiKeyEnv`-Variable muss im Container gesetzt sein – `docker-compose.yml` um `OPENAI_API_KEY: ${OPENAI_API_KEY:-}`, `ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}` usw. ergänzen (nur Namen, die die Registry nutzt).
   - `--suite <id>`: spielt alle Szenarien der Suite `repeat`-mal für das gewählte Modell; mit `--models all` für alle Registry-Einträge. Reihenfolge verschränkt (Modell A Szenario 1, Modell B Szenario 1, …), damit Tageszeit-/Anbieterlast-Effekte sich verteilen.
   - Neue Felder je Datensatz:
     ```json
     {"suite": "leaderboard-v1", "model_id": "deepseek-chat", "provider_host": "api.deepseek.com",
      "tokens_in": 182344, "tokens_out": 9120, "requests": 41, "cost_usd": 0.0593,
      "duration_s": 742, "commit": "…", "world_template": "lab-v1", "seed": "4242",
      "skills_hash": "sha256:…", "temperature": 0.2, "max_steps": 200}
     ```
     `cost_usd = tokens_in/1e6*price.in + tokens_out/1e6*price.out` zum Zeitpunkt des Laufs, gerundet auf 4 Stellen. `duration_s` = Zeit von `aibrain task` bis Ende `wait_for_agent()`.
   - Vor jedem Modell: `doctor` (OPS-4) für dessen Key; FAIL → für dieses Modell `infra`-Datensätze, die anderen laufen weiter.
5. **Ablage der Suite-Läufe:** Suite-Datensätze landen in `state/leaderboard-runs.jsonl` (gleiches Format), damit `docs/PROGRESS.md` und `next_scenario()` des Stundenlabors davon unberührt bleiben. `write_progress()` liest diese Datei nicht.

### OPS-5b · Export und tägliche Veröffentlichung
6. **`scripts/leaderboard_export.py --suite leaderboard-v1 --out <pfad>/leaderboard.json`:**
   - Liest `state/leaderboard-runs.jsonl`, ignoriert `infra` und `invalid`, berücksichtigt nur Läufe mit `start_probe_ok == true` (OPS-1).
   - Fenster: die letzten 14 Tage je (Modell, Szenario), höchstens 9 Läufe (?).
   - Aggregat je Zelle: `runs`, `passes`, `pass_rate`, `median_duration_s`, `median_steps`, `median_cost_usd`, `last_ts`, `evidence` (Liste `{ts, passed, checks:[{name, ok, detail}], commit}`).
   - Rangliste je Modell: `scenarios_solved` (Zellen mit `pass_rate ≥ 0.5`), dann `mean_pass_rate`, dann `median_cost_usd` (aufsteigend).
   - **Nicht** exportiert: Feld `agent` (freier Modelltext), `inventory*`, Positionen, `provider_host` interner Gateways, Dateipfade.
   - Schema-Version `"schema": 1`, `"generated_at"`, `"suite"`, `"scenarios": [{id, title, goal}]` aus `lab.SCENARIOS`.
7. **Veröffentlichung:** Branch `leaderboard-data` (verwaist, nur `leaderboard.json` + `README.md`). Der tägliche Job checkt ihn in einem eigenen Worktree aus (`git worktree add .local/leaderboard-data leaderboard-data`), schreibt die Datei, committet `data: leaderboard <datum>` und pusht nur diesen Branch. Abrufbar unter `https://raw.githubusercontent.com/kaiffeetasse/aibrain-minecraft/leaderboard-data/leaderboard.json`. Kein Commit auf `main`.
8. **Täglicher Job:** Hermes-Cronjob „AIBrain Bestenliste" (neu, 1× täglich, z. B. 02:00) mit Schritten: `scripts/sync_repo.sh` → `scripts/doctor.py` → `python3 scripts/lab.py --suite leaderboard-v1 --models all --budget-minutes 360` → `leaderboard_export.py` → Push `leaderboard-data`. `--budget-minutes` beendet die Suite nach Zeitbudget und setzt am nächsten Tag an der nächsten offenen (Modell, Szenario, Wiederholung) fort (Fortschritt in `state/leaderboard-cursor.json`, gitignored). Den Lab-Lock (`state/lab.lock`) teilt er mit dem Stundenlabor; das Stundenlabor pausiert, solange die Suite läuft (OPS-6).

### OPS-5c · Web-Seite
9. **`web/src/app/leaderboard/page.tsx`** (Server Component, öffentlich, kein Token): `fetch(LEADERBOARD_URL, { next: { revalidate: 3600 } })`, `LEADERBOARD_URL` aus Env (Default: Raw-URL oben). Darstellung:
   - Kopf: Suite, Stand (`generated_at`), Anzahl Modelle/Läufe, Satz „Jedes Ergebnis ist per RCON/NBT geprüft, nicht aus der Antwort des Modells".
   - Rangliste (Modell, gelöste Szenarien, mittlere Erfolgsquote, Kosten pro Lauf).
   - Matrix Modell × Szenario: Zelle `2/3 · 12 min · $0.06`, Farbe nach `pass_rate`; Klick öffnet die Belege (Prüfname, ok, Detail, Commit-Link `https://github.com/kaiffeetasse/aibrain-minecraft/commit/<sha>`).
   - Methodik-Abschnitt: Welt-Template/Seed, Temperatur, Schrittbudget, Preisstand, Ausschluss von INFRA/INVALID.
   - Typen in `web/src/lib/leaderboard.ts` (`LeaderboardV1`); bei Schema ≠ 1 eine Fehlermeldung statt leerer Tabelle.
10. **Link** von `web/src/app/page.tsx` (Landing) auf `/leaderboard`; Deployment wie bisher (`web/compose.yaml`), ohne neue Secrets.

## Akzeptanzkriterien
- [ ] AC1 `python3 scripts/lab.py --suite leaderboard-v1 --model deepseek-chat --repeat 1 --only wood-to-sword` schreibt einen Datensatz in `state/leaderboard-runs.jsonl` mit allen Feldern aus Schritt 4; `tokens_in > 0`, `cost_usd > 0`, `duration_s > 0`; `docs/PROGRESS.md` bleibt unverändert (`git diff --quiet docs/PROGRESS.md`).
- [ ] AC2 Unabhängige Gegenprobe des Modells: im Serverlog steht `Agent task started: … (model <model>, …)` mit dem Registry-Modell des Datensatzes.
- [ ] AC3 `leaderboard_export.py` erzeugt JSON, das gegen das neue Schema `scripts/leaderboard_schema.json` validiert (Unit-Test), keinen Schlüssel `"agent"` und keinen API-Key enthält (Suche mit dem echten Key als Suchstring, ohne ihn auszugeben).
- [ ] AC4 Nach dem täglichen Job zeigt `git log -1 origin/leaderboard-data` einen Commit vom selben Tag; `git log -1 origin/main` wurde vom Job nicht verändert.
- [ ] AC5 `curl -s https://aibrain.kai.gg/leaderboard` liefert HTTP 200 und enthält mindestens drei Modellnamen und dieselben Szenario-IDs für alle drei (VISION §6).
- [ ] AC6 An sieben aufeinanderfolgenden Tagen ist `generated_at` jeweils vom Tag (Abruf per `curl … | jq .generated_at`).
- [ ] AC7 Ein manuell als `invalid` markierter Datensatz taucht nach dem Export in keiner Zelle auf (Zähler `runs` unverändert).

## Testplan
- **Unit:** `scripts/test_leaderboard_export.py` – Aggregation (Median, `pass_rate`, Rangfolge, Ausschluss `infra`/`invalid`/`start_probe_ok:false`, Feld-Whitelist). `scripts/test_lab.py` – `cost_usd`-Berechnung; Schreiben der `aibrain.json` ändert nur die vier `llm`-Schlüssel und `agent.maxSteps`. Java: `AgentControllerUsageTest` (Summierung von `usage` über mehrere Antworten, fehlendes `usage` → Flag). Web: `pnpm lint`, `pnpm build`; Komponententest optional (?).
- **Live:** Ein Modell, ein Szenario (AC1/AC2) → drei Modelle, ein Szenario → Export → Branch-Push → lokale Web-Seite (`pnpm dev --port 3100` mit `LEADERBOARD_URL=http://127.0.0.1:8000/leaderboard.json`, ausgeliefert per `python3 -m http.server 8000` aus dem Export-Ordner) → Deployment → AC5; sieben Tage beobachten (AC6).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A JSON auf Branch `leaderboard-data`, Seite liest Raw-URL mit ISR (empfohlen) | Keine Konflikte auf `main`; Historie des Rankings im Branch; Web braucht keinen Zugriff auf den Laborrechner | Raw-GitHub als Abhängigkeit (Cache ~5 min) | Standard |
| B `leaderboard.json` auf `main` committen | Ein Ort | Täglicher Commit auf `main` erhöht Merge-Konflikte (OPS-6) | Nicht empfohlen |
| C Laborrechner schiebt die Datei per `scp` in den Web-Container | Kein GitHub nötig | SSH-Schlüssel des Produktivservers auf dem Laborrechner; Kopplung | Wenn das Repo privat wird |
| D Datenbank (SQLite/Postgres) hinter einer API | Abfragen, Filter, Historie | Betrieb, Backup, Sicherheit | Ab mehreren Suiten und vielen Modellen |
| E Externe Benchmark-Plattform | Reichweite | Kontrolle über Methodik und Prüfungen geht verloren | Ergänzend später |

**Was wäre, wenn …**
- … ein Anbieter keine `usage`-Felder liefert → `tokens_*` = null, `usage_missing: true`, Kosten „n/a" auf der Seite; Modell bleibt in der Rangliste, Kosten-Tiebreak entfällt.
- … ein Modell keine Tool-Calls (Function Calling) kann → Doctor-Vorprobe `aibrain doctor deep` (OPS-4) mit einem Werkzeugaufruf; scheitert sie, wird das Modell nicht in die Suite aufgenommen und auf der Seite als „nicht kompatibel" geführt.
- … die Suite nicht in einen Tag passt (6 Szenarien × 3 Wiederholungen × 3 Modelle × ~15–30 min ≈ 13–27 h) → Zeitbudget + Cursor (Schritt 8) und 14-Tage-Fenster; die Seite zeigt je Zelle `last_ts`. Alternativ zweite Serverinstanz (zweites Compose-Projekt mit eigenen Ports) (?).
- … ein Anbieter seine Preise ändert → `price_as_of` in der Registry; alte Läufe behalten ihren berechneten `cost_usd`; die Seite nennt den Preisstand.
- … ein Code-Fix das Ergebnis eines Modells verbessert → `commit` je Lauf; die Seite zeigt den Commit-Bereich des Fensters. Bei größeren Änderungen am Harness neue Suite-Version, damit Vergleiche fair bleiben.
- … der tägliche Job ausfällt → Seite zeigt den alten Stand mit Datum; ein Hinweis „älter als 48 h" erscheint, wenn `generated_at` älter ist.

## Risiken und offene Fragen
- **Welche drei Modelle?** Und wer zahlt die API-Kosten der Suite (geschätzt: ~0,05–1 $ pro Lauf je nach Modell (?))?
- **Laborzeit:** teilt sich die Suite den einen Testserver mit dem Stundenlabor (Pause) oder bekommt sie eine eigene Instanz?
- **Vergleichbarkeit:** Skills `repo` statt `live` (OPS-1, Schritt 6) – sonst bevorzugt die Bestenliste das Modell, das das Stundenlabor gerade nutzt.
- **Rechtliches/Marketing:** Modellnamen und Ergebnisse öffentlich nennen – Nutzungsbedingungen der Anbieter zu Benchmarks prüfen (?).
- Freie Modelltexte (`agent`) werden bewusst nicht veröffentlicht; falls gewünscht, nur gekürzt und nach Prüfung.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
