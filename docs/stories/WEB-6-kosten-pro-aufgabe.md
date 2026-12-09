# WEB-6 · Kosten pro Aufgabe auswerten und im Dashboard anzeigen

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung |
| **Priorität** | P2 (für die Abo-Kalkulation Pflicht vor H3) |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage): **6a** Summen und Gegenprobe im Mod/Skript (S), **6b** Dashboard (S–M) |
| **Abhängig von** | **TOK-1** (Messung: `Usage`, `UsageMeter`, `usage.jsonl`, `/aibrain usage`, Preise in `llm.price`). AI-1 (Budget `hardUsdPerTask`, Aufteilung `tiers`). WEB-3 (Verlauf-Panel, `aibrain history`). WEB-5 (Auth). Nutzer: OPS-5 (Bestenliste), BOT-7 (Step-Budget mit Messwerten) |
| **Quelle** | TODO P2 „Kosten: Token-Verbrauch pro Aufgabe messen und im Dashboard anzeigen"; VISION §4 (Abo inklusive KI, Kostenmessung Pflicht), VISION §10 Frage 3 („Token pro Spielstunde"); KNOWN_ISSUES #7 |
| **Status** | **6b live 2026-12-09** — Kostenkarte auf `/runs`: Kacheln „Heute“, „7 Tage“, „Ø pro Aufgabe“, „Ø pro Spielstunde“ plus Tabelle je Aufgabe (Zeit, Aufgabe, Rolle, Token ein/Cache/aus, USD, Dauer) aus `telemetry/usage.jsonl` über `GET /api/costs?days=1..30` (`web/src/lib/costs.ts`, `components/costs-panel.tsx`); fehlt ein Preis, steht „Preis fehlt“ und die Aufgabe zählt als `unpriced`, geschätzte Werte tragen „≈“; Skill-Läufe ohne LLM werden als eigene Zahl gezeigt, nicht verschwiegen. **Belegt:** 123 Vitest (+12 Kostenfälle), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200), Playwright 1440/390 mit Login-Cookie: `scrollWidth == innerWidth` (390: 390/390 nach Fix der Fußzeile), 0 Console-Fehler, 0 4xx/5xx, Kachelwerte = API (`$0,05` / `$1,71` / `$0,0070` / `$0,71`), Dark-Mode über Tokens (`card` `lab(6,67 …)`); **Gegenprobe identisch**: `scripts/usage_crosscheck.py --json` = API Feld für Feld (244 Aufgaben, 1,706464 $, 0,7055 $/h, beide Telemetrie-Dateien), 9 Python-Unit-Tests. Screenshots `docs/web/web6-costs-{1440,390,dark-1440}.png`, Muster `docs/research/web6-cost-display.md`. Abweichung zur Skizze: **kein** RCON `usage totals` — das Web liest die Telemetrie direkt (eine Quelle, keine Java-Änderung im Produkt-Track). Offen: AC1–AC5/AC7 brauchen den Fake-LLM/`usage totals` aus Teil 6a (Kern-Track) und die Anbieter-Zahlen eines echten Fensters; AC6 gilt für `/api/costs` statt `/api/usage`. |

## User Story
Als Projektinhaber möchte ich im Dashboard für jede Aufgabe Token und Kosten sehen und Summen pro Tag,
pro Aufgabe und pro Spielstunde ablesen, damit ich das Abo mit Fair-Use-Grenze kalkulieren und Modelle
vergleichen kann.

## Ausgangslage (Ist-Zustand)
- Heute liest niemand `usage` aus den LLM-Antworten (`agent/LlmClient.java` gibt das JSON zurück,
  `AgentController.handleResponse` wertet nur `choices` aus).
- **TOK-1** legt die Messung an: `agent/Usage.java`, `agent/UsageMeter.java`, eine Zeile pro Aufgabe in
  `config/aibrain/telemetry/usage.jsonl` (Schema `aibrain.usage/1` mit `task_id`, `task`, `source`,
  `started`, `ended`, `duration_ms`, `outcome`, `llm{calls,prompt,completion,cacheHit,cacheMiss,reasoning,usd,latencyMs,estimated}`,
  `by_phase`, `tool_calls`, `model`, `commit`), RCON `/aibrain usage` (letzte Zeile) und `/aibrain usage live`.
  Preise kommen aus `llm.price` (`{"currency":"USD","perMillion":{"inputHit":…,"inputMiss":…,"output":…}}`).
- **AI-1** ergänzt `tiers` und das Budget (`budget.softUsdPerTask`, `budget.hardUsdPerTask`,
  `fail("budget exceeded …")`).
- Was fehlt und hier gebaut wird: Summen über Zeiträume, Kosten pro Spielstunde, eine Gegenprobe gegen die
  Anbieterzahlen, ein deterministischer Test-Endpunkt (Fake-LLM) und die Anzeige in der Web-Konsole.

## Ziel (Soll-Zustand)
- RCON `aibrain usage totals [days]` liefert Summen (heute, N Tage) aus `usage.jsonl`.
- Das Dashboard zeigt je Aufgabe Token (ein/Cache/aus) und Kosten sowie Kacheln „Heute", „7 Tage",
  „Ø pro Aufgabe", „Ø pro Spielstunde". Fehlt ein Preis, steht dort „Preis fehlt", nicht 0. Geschätzte
  Werte tragen „≈".
- Eine dokumentierte Gegenprobe zeigt, dass die gezählten Token zu den Anbieterzahlen passen.

## Umsetzung

### Teil 6a – Summen und Testhilfen
1. **Anforderung an TOK-1** (dort umsetzen, hier nur prüfen): Fehlt `llm.price` oder ein Wert darin, ist
   `llm.usd` in `usage.jsonl` `null`, nicht `0`. Zusätzlich `"priced": false`. Schreibt TOK-1 bereits `0`,
   ergänzt diese Story nur das Feld `priced` in `UsageMeter.finish`. (?) Mit TOK-1 abstimmen.
2. `src/main/java/gg/kai/aibrain/agent/UsageTotals.java` (neu, reine Funktion ohne Minecraft-Klassen):
   ```java
   public static JsonObject compute(List<JsonObject> lines, Instant now, int days);
   ```
   Sie liest höchstens die letzten 5000 Zeilen, überspringt kaputte Zeilen, rechnet in UTC und liefert:
   ```json
   {"today": {"tasks": 7, "ok": 5, "calls": 280, "prompt": 3412000, "cacheHit": 2600000,
              "completion": 51000, "usd": 0.231, "unpricedTasks": 0, "estimatedTasks": 0,
              "playSeconds": 2400, "usdPerPlayHour": 0.3465},
    "days": {"n": 7, "tasks": 31, "…": "…"},
    "byModel": {"deepseek-chat": {"tasks": 31, "usd": 0.97}},
    "price": {"configured": true, "currency": "USD"}}
   ```
   - `usd` summiert nur Aufgaben mit `priced != false`; `unpricedTasks` zählt den Rest.
   - `playSeconds` = Σ `duration_ms`/1000.
   - `usdPerPlayHour` = `usd / playSeconds × 3600`, `null` bei `playSeconds == 0`.
   - `byModel` nutzt `model` bzw. die AI-1-Felder `tiers`, wenn vorhanden.
3. `BotCommands` (ändern): Unterbefehl `aibrain usage totals [days]` (1–30, Default 7) gibt einzeilig das
   JSON aus Schritt 2 aus. Er liest `usage.jsonl` über denselben Pfad wie TOK-1.
4. `scripts/fake_llm.py` (neu, nur falls TOK-1 keinen Stub mitbringt): OpenAI-kompatibler Stub
   (`http.server`, `--port`). Er antwortet auf `/chat/completions` beim ersten Aufruf mit einem
   `get_state`-Toolcall, beim zweiten mit `finish(success=true)`, jeweils mit
   `usage: {"prompt_tokens":100,"completion_tokens":10,"prompt_cache_hit_tokens":40,"prompt_cache_miss_tokens":60}`.
   Mit `--no-usage` lässt er `usage` weg, mit `--status 402` antwortet er mit HTTP 402.
5. `scripts/usage_crosscheck.py` (neu): liest `usage.jsonl` für ein Zeitfenster (`--from`, `--to`) und
   summiert `prompt`/`completion`. Den Vergleich mit der Nutzungsübersicht des Anbieters trägt der Mensch
   ein (`--provider-prompt`, `--provider-completion`). Das Skript gibt die Abweichung in Prozent aus und
   hängt einen Datensatz `{"id":"usage-crosscheck",…}` an `state/runs.jsonl` an.

### Teil 6b – Anzeige im Web
6. `web/src/app/api/usage/route.ts` (neu, `guarded`, Rolle viewer, WEB-5): `GET ?days=7` → RCON
   `aibrain usage totals <days>` und `aibrain usage live` (TOK-1), Antwort
   `{"totals":{…},"live":{…}|null}`. `ALLOWED` in `web/src/lib/agent.ts` um
   `^aibrain usage( live| totals( \d{1,2})?)?$` ergänzen.
7. Dashboard (Komponenten aus WEB-3 in `web/src/app/dashboard/_components/`):
   - `HistoryPanel.tsx`: Spalten „Tokens (ein/Cache/aus)" aus `llm.prompt`, `llm.cacheHit`,
     `llm.completion` und „Kosten" aus `llm.usd`. `null` zeigt „Preis fehlt", `estimated` zeigt „≈".
     Tabellenziffern, Mono.
   - `CostTiles.tsx` (neu): „Heute", „7 Tage", „Ø pro Aufgabe", „Ø pro Spielstunde"; bei unbepreisten
     Aufgaben der Zusatz „n ohne Preis". Läuft eine Aufgabe, zeigt eine Zeile „laufend: 41 Calls · 512 k Token"
     aus `usage live`.
   - Formatierung in `web/src/lib/format.ts` (neu): `formatTokens(512340)` → `512 k`,
     `formatCost(null)` → „Preis fehlt", Währung aus `price.currency`, keine Umrechnung.
   - Ohne WEB-3 reicht eine eigene Karte im heutigen `dashboard/page.tsx`, die alle 10 s `/api/usage` abfragt.

## Akzeptanzkriterien
- [ ] AC1 Deterministisch: `llm.baseUrl` zeigt auf `scripts/fake_llm.py`, `llm.price` =
  `{"currency":"USD","perMillion":{"inputHit":0.5,"inputMiss":1.0,"output":2.0}}`, `aibrain task "test"`.
  `aibrain usage` (TOK-1) zeigt `llm.calls` = 2, `prompt` = 200, `completion` = 20. `usd` =
  (80 × 0.5 + 120 × 1.0 + 20 × 2.0) / 1e6 = `0.0002`.
- [ ] AC2 Summen: Nach drei solchen Aufgaben liefert `aibrain usage totals 1`
  `today.tasks` = 3, `today.calls` = 6, `today.usd` = `0.0006`. `usdPerPlayHour` passt zu Σ `duration_ms`.
- [ ] AC3 Ohne Preis: `llm.price` entfernt → neue Zeile hat `usd: null`, `priced: false`. `totals.today.unpricedTasks`
  steigt um 1, `today.usd` bleibt unverändert.
- [ ] AC4 Fehlerfall: Fake-LLM `--status 402` → `aibrain agent` zeigt `FAIL agent: model call failed: LLM HTTP 402 …`.
  Die Zeile in `usage.jsonl` hat `outcome:"FAIL"` und wird in `totals` gezählt.
- [ ] AC5 Gegenprobe: Ein echter DeepSeek-Lauf (`python3 scripts/lab.py --next`) und danach
  `scripts/usage_crosscheck.py` mit den Werten aus der Anbieter-Übersicht ergeben eine Abweichung ≤ 5 %.
  Datensatz in `state/runs.jsonl`. (?) Nur möglich, wenn im Fenster niemand sonst denselben Key nutzt.
- [ ] AC6 Dashboard (Browser-Check): Die Werte in `[data-testid=history-row]` und in den Kostenkacheln
  stimmen mit `GET /api/usage` und `GET /api/history` überein (`javascript_tool`). Ohne Preis steht „Preis fehlt".
- [ ] AC7 Persistenz: Nach `docker compose restart mc` liefert `aibrain usage totals 1` dieselben Werte.

## Testplan
- **Unit:**
  - `src/test/java/gg/kai/aibrain/agent/UsageTotalsTest.java`: UTC-Tagesgrenze, `days`-Fenster, kaputte
    Zeilen, `priced:false`, `estimated`, `playSeconds == 0`, `byModel` mit und ohne `tiers`.
  - `scripts/test_fake_llm.py` (Antwortfolge, `--no-usage`, `--status`), `scripts/test_usage_crosscheck.py`
    (Fenster, Prozentrechnung).
  - Web (vitest, siehe WEB-2): `format.test.ts`, `usage-route.test.ts` (RCON gemockt, `null` bleibt `null`).
- **Live:** `docker compose up -d mc`; Fake-LLM auf dem Host (`python3 scripts/fake_llm.py --port 18890`,
  `baseUrl` `http://host.docker.internal:18890`); AC1–AC4, AC7 per RCON; danach `baseUrl` zurück, AC5
  mit einem Labor-Lauf; AC6 im Browser-Pane. Lauf als `{"id":"web-costs",…}` in `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Summen im Mod aus `usage.jsonl` (TOK-1), Anzeige im Web über RCON | Eine Datenquelle für Web, Labor, Bestenliste (OPS-5) und Budget (AI-1); keine Doppelzählung | Summen werden pro Aufruf aus der Datei gerechnet | Jetzt |
| B Summen im Web aus `aibrain history` berechnen | Kein Mod-Code | Nur so viele Aufgaben wie RCON trägt (≤ 50); Labor-Skripte hätten keine Summen | Notlösung, falls Mod-Änderung blockiert |
| C Kosten aus der Billing-API/Übersicht des Anbieters | Tatsächlich berechneter Betrag | Nicht pro Aufgabe zuordenbar, verzögert, anbieterspezifisch | Nur Gegenprobe (AC5) |
| D LLM-Proxy (z. B. LiteLLM) loggt Kosten zentral | Auch für den Python-Agenten | Weiterer Dienst; Zuordnung zur Aufgabe nur über Header | Falls AI-1 ohnehin einen Proxy einführt |

**Was wäre, wenn …**
- … der Anbieter die Preise ändert → Jede Zeile in `usage.jsonl` trägt ihr damaliges `usd`. Alte Aufgaben
  werden nicht neu bewertet. In der Config kommt zu `llm.price` ein Feld `checked` (Datum). Die UI zeigt
  einen Hinweis, wenn es älter als 90 Tage ist (?, Feld mit TOK-1/AI-1 abstimmen).
- … eine Aufgabe nach einem Absturz nie `finish` erreicht → Es entsteht keine Zeile, die Token fehlen in den
  Summen. Die Gegenprobe (AC5) macht das sichtbar. Abhilfe wäre ein Zwischenstand von `UsageMeter.live()`
  auf der Platte; Vorschlag an TOK-1.
- … Modell-Routing (AI-1) mehrere Modelle in einer Aufgabe nutzt → `byModel` summiert über `tiers`. Die
  Kacheln zeigen nur Summen und bleiben gültig.
- … die Bestenliste (OPS-5) Kosten öffentlich zeigt → Es gelten dieselben Felder. Ob die Kosten dort
  erscheinen dürfen, entscheidet der Projektinhaber.
- … der Fake-LLM in Produktion versehentlich als `baseUrl` stehen bleibt → Alle Aufgaben kosten dann
  „0,0002" und der Agent tut nichts Sinnvolles. `scripts/doctor.py` (OPS-4) sollte `baseUrl` auf
  `localhost`/`host.docker.internal` als Warnung melden.

## Risiken und offene Fragen
- Die Story hängt am TOK-1-Schema. Ändert TOK-1 Feldnamen, müssen `UsageTotals` und die Web-Typen mitziehen.
  TOK-1 hält das Format fest (TOK-1, Risiken).
- `null` statt `0` für fehlende Preise ist eine Anforderung an TOK-1 (Schritt 1) und noch nicht abgestimmt (?).
- Kosten fehlgeschlagener Requests (Timeouts nach Teilverarbeitung) sind unbekannt. Sie werden nur gezählt.
- **Entscheidung für den Projektinhaber:** echte Preise in `llm.price` eintragen (Quelle und Datum); ob Kosten
  öffentlich in OPS-5 erscheinen; welcher Tages- oder Monatsdeckel für das Abo gelten soll (gemeinsam mit
  AI-1 `budget` und BOT-7).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: erste gemessene „Kosten pro Spielstunde" aus einem Survival-Lauf in VISION §10 Frage 3 nachgetragen.
