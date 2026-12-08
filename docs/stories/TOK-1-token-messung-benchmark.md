# TOK-1 · Token- und Erfolgsmessung mit Benchmark-Set einfacher Aufgaben

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P0 (Voraussetzung für jede Messung in TOK-2 bis TOK-8, AI-1, WEB-6) |
| **Horizont** | H1/H2 (VISION §4 „Kostenmessung pro Aufgabe ist Pflicht", §10 Frage 3) |
| **Aufwand** | M (1–2 Tage) für Zähler und `bench.py`, danach ein Tag Baseline-Läufe |
| **Abhängig von** | – . Nutzt, wenn vorhanden: OPS-1 (Welt-Template, fester Seed), AI-1 (`task_id`, Tier-Feld). AI-1 Schritt 5 verweist ausdrücklich auf diesen Zähler |
| **Quelle** | VISION §4, §5, §10.3; TODO P2 „Kosten"; Auftrag des Projektinhabers (einfache Dinge kosten zu viele Tokens) |
| **Status** | **fertig 2026-12-08** — Zähler, `bench.py`, Baseline E-000 (40 gültige Läufe), s. Akzeptanzkriterien |

## User Story
Als Projektinhaber möchte ich für eine feste Liste einfacher Aufgaben wissen, wie viele
LLM-Aufrufe, Tokens, Dollar und Sekunden der Agent braucht und ob die Aufgabe nachweisbar
gelungen ist. Nur so kann ich neue Ansätze gegen den heutigen Stand vergleichen und die
Abo-Kalkulation (VISION §10.3) rechnen.

## Ausgangslage (Ist-Zustand)
- `agent/LlmClient.java` gibt das Antwort-JSON zurück. Das Feld `usage` liest niemand
  (`grep -rn "usage\|prompt_tokens" src/main` findet nichts). Kosten pro Aufgabe sind unbekannt.
- `agent/AgentController.java` schickt in **jedem** Schritt (`sendRequest()`) den Systemprompt
  (rund 4.000 Zeichen, also etwa 1.100 Tokens (?)), alle Tool-Schemas aus `ToolRegistry.schemas()`
  (34 Tools; die String-Literale in `agent/tools/*.java` umfassen etwa 10.400 Zeichen, also etwa
  3.000–3.500 Tokens (?)) und bis zu `maxHistoryMessages` = 40 Nachrichten.
  Eine grobe Schätzung ergibt 8.000–20.000 Prompt-Tokens je Schritt (?). Gemessen ist das nicht.
- `scripts/lab.py` zählt nur `steps` aus dem Serverlog (`agent_steps_since`). Belegte Werte aus
  `state/runs.jsonl`: `wood-to-sword` 13 Schritte (22:33, ungültiger PASS, Backlog 13),
  `torch-light` 112 Schritte (20:02 PASS), `furnace-smelt` 92 (22:31 PASS), `bow-from-spider`
  bis 295 Schritte. Bei 112 Schritten wären es geschätzt über 1 Mio. Prompt-Tokens für
  „4 Fackeln" (?).
- Labor-Szenarien sind keine kleinen Einzelaufgaben. Sie kombinieren mehrere Stufen,
  Startpositionen sind zufällig (KNOWN_ISSUES #10, OPS-1), und dieselbe Aufgabe wird selten
  wiederholt. Für einen Vergleich von Ansätzen fehlt ein fester Satz kurzer Aufgaben mit
  Wiederholungen.

## Ziel (Soll-Zustand)
- Jeder LLM-Aufruf wird mit Tokens, Cache-Treffern, Kosten, Latenz und Phase gezählt. Jede Aufgabe
  schreibt eine Zeile `usage.jsonl`. `/aibrain usage` liefert sie per RCON.
- `scripts/bench.py` spielt 8 einfache Aufgaben je N-mal, prüft den Erfolg per RCON/NBT und schreibt
  pro Lauf einen Datensatz mit Erfolg, Tokens, Calls, USD und Dauer nach `state/runs.jsonl`.
- Die Baseline des heutigen Agenten (Variante A) ist gemessen und steht in `docs/EXPERIMENTS.md`
  (Format in TOK-8).

## Umsetzung
1. **`agent/Usage.java`** (neu, `record`):
   `Usage(int prompt, int completion, int cacheHit, int cacheMiss, int reasoning, boolean estimated)`.
   `static Usage from(JsonObject response, int promptChars)` liest `usage.prompt_tokens`,
   `completion_tokens`, `prompt_cache_hit_tokens`, `prompt_cache_miss_tokens`,
   `completion_tokens_details.reasoning_tokens`. Fehlende Felder zählen als 0. Fehlt `usage`
   ganz, wird `ceil(promptChars / 3.5)` geschätzt und `estimated=true` gesetzt.
2. **`agent/UsageMeter.java`** (neu, ohne Minecraft-Klassen, damit unit-testbar). Diese Klasse ist
   die eine Zählstelle, die AI-1 um `tier` erweitert:
   ```java
   public final class UsageMeter {
     public enum Phase { LOOP, TRANSLATE, EXECUTE, REPAIR, VERIFY, DECISION, REFLEX }
     public void start(String taskId, String taskText, String source, String variant);
     public void addLlm(Phase phase, String model, Usage usage, long latencyMs);
     public void addDecision(String provider, String model, int inputTokens, long latencyMs, double usd);
     public void addSkill(String name, JsonObject args, boolean ok, long ms);
     public void addToolCall(String name);
     public void addInterrupt(String reflex);
     public JsonObject finish(String outcome, String detail);   // schreibt usage.jsonl
     public JsonObject live();
   }
   ```
   Kosten kommen aus der Config, nie aus Code (`llm.price`, gleiches Format wie AI-1
   `tiers.*.price`): `{"currency":"USD","perMillion":{"inputHit":…,"inputMiss":…,"output":…}}`.
   Formel: `(cacheHit*inputHit + cacheMiss*inputMiss + completion*output) / 1e6`. Liefert der
   Anbieter keine Hit/Miss-Aufteilung, zählt `prompt` als Miss. Startwerte: die Preise aus AI-1
   (DeepSeek-Seite, abgerufen 2026-12-07). Vor der ersten Baseline auf
   <https://api-docs.deepseek.com/quick_start/pricing> gegenprüfen (?).
3. **`LlmClient`**: Latenz messen (`System.nanoTime()` um `sendAsync`). Die Zahl der Zeichen im
   Request-Body wird für die Schätzung mitgegeben. Die Antwort bekommt die Felder
   `_latencyMs` und `_promptChars`. AI-1 ersetzt das später durch `LlmResponse`, das Ergebnis ist
   dasselbe.
4. **`AgentController`**:
   - `submit(task)` erzeugt `task_id` im Format `yyyyMMdd-HHmmss-<4 hex>` (dasselbe Format wie AI-1
     und die AI-3-Traces) und ruft `meter.start(...)` auf. `source` ist `command|chat|web|bench|lab`.
     Gesetzt wird es über die neue Überladung `submit(String task, String source)`;
     `/aibrain task` bleibt `command`.
   - Nach jeder Antwort ruft `handleResponse` `meter.addLlm(Phase.LOOP, model, usage, latency)` auf.
     Bei jedem Tool-Aufruf folgt `addToolCall(name)`.
   - Eine Logzeile je Aufruf (Quelle für Kontrollsummen):
     `LLM usage task={} phase={} model={} prompt={} completion={} hit={} miss={} reasoning={} ms={} usd={}`.
   - `finishAgent`/`fail`/`cancel` → `meter.finish("OK"|"FAIL"|"CANCELLED", detail)`.
5. **Persistenz**: `config/aibrain/telemetry/usage.jsonl`, eine Zeile pro Aufgabe:
   ```json
   {"schema":"aibrain.usage/1","task_id":"20261207-101500-3f2a","task":"hol 10 holz",
    "source":"bench","variant":"A","bench_id":"B1-wood-10","rep":2,
    "started":"2026-12-07T10:15:00","ended":"2026-12-07T10:18:41","duration_ms":221000,
    "outcome":"OK","detail":"…",
    "llm":{"calls":14,"prompt":151200,"completion":2310,"cacheHit":120000,"cacheMiss":31200,
           "reasoning":0,"usd":0.0127,"latencyMs":48100,"estimated":false},
    "by_phase":{"LOOP":{"calls":14,"prompt":151200,"completion":2310,"usd":0.0127}},
    "decision":{"calls":0,"input_tokens":0,"usd":0.0,"latencyMs":0},
    "tool_calls":{"total":14,"by_name":{"scan_blocks":3,"mine_nearest":2,"move_to":6,"inventory":2,"finish":1}},
    "skills":[],"interrupts":[],"model":"deepseek-chat","commit":"b4e4f0f"}
   ```
   Das JSON-Schema liegt als `docs/schemas/usage.schema.json` bei (neu; Pflichtfelder: `schema`,
   `task_id`, `outcome`, `llm.calls`, `llm.prompt`, `llm.completion`, `llm.usd`, `duration_ms`).
   `bench_id`, `rep` und `variant` setzt der Befehl aus Schritt 6. AI-1 ergänzt `tiers`, TOK-2
   `skills`, TOK-3 `interrupts`, TOK-6 `decision`.
6. **RCON-Befehle** in `command/BotCommands.java`:
   - `/aibrain usage` gibt die letzte Zeile aus `usage.jsonl` als JSON zurück.
   - `/aibrain usage live` gibt `meter.live()` zurück.
   - `/aibrain usage tag <bench_id> <rep> <variant>` setzt die Felder für die **nächste**
     Aufgabe, damit das Benchmark-Skript Datensätze zuordnen kann.
7. **Benchmark-Aufgaben** `scripts/bench_tasks.json` (neu). Jede Aufgabe hat eine feste
   Start-Situation, Formulierungen in Deutsch und Englisch (auch Korpus für TOK-5) und
   RCON-Prüfungen:
   ```json
   [{"id":"B1-wood-10","title":"10 Holz","prompts":{"de":["hol 10 holz","fäll bäume bis du 10 stämme hast"],
     "en":["get 10 wood","chop 10 logs"]},
     "start_inventory":{},"setup":["difficulty peaceful","time set day"],
     "checks":[{"type":"gained_tag","tag":"#minecraft:logs","min":10},{"type":"alive"}],"timeout_s":600},
    {"id":"B2-stone-10","title":"10 Bruchstein mit Holzspitzhacke","prompts":{"de":["bau 10 stein ab"],"en":["mine 10 stone"]},
     "start_inventory":{"minecraft:wooden_pickaxe":1},"checks":[{"type":"gained","item":"minecraft:cobblestone","min":10}],"timeout_s":600},
    {"id":"B3-wooden-pickaxe","title":"Holzspitzhacke aus dem Nichts","prompts":{"de":["mach dir eine holzspitzhacke"],"en":["craft a wooden pickaxe"]},
     "start_inventory":{},"checks":[{"type":"gained","item":"minecraft:wooden_pickaxe","min":1}],"timeout_s":900},
    {"id":"B4-kill-zombie","title":"Zombie töten","prompts":{"de":["töte den zombie"],"en":["kill the zombie"]},
     "start_inventory":{"minecraft:wooden_sword":1},
     "setup":["difficulty normal","scoreboard objectives remove bench_zk","scoreboard objectives add bench_zk minecraft.killed:minecraft.zombie",
              "execute at @p[name={bot}] run summon minecraft:zombie ~8 ~ ~ {PersistenceRequired:1b}"],
     "checks":[{"type":"score","objective":"bench_zk","min":1},{"type":"alive"}],"timeout_s":300},
    {"id":"B5-sand-8","title":"8 Sand sammeln","prompts":{"de":["sammel 8 sand"],"en":["collect 8 sand"]},
     "start_inventory":{},"setup":["execute at @p[name={bot}] run fill ~10 ~-1 ~10 ~12 ~-1 ~12 minecraft:sand"],
     "checks":[{"type":"gained","item":"minecraft:sand","min":8}],"timeout_s":600},
    {"id":"B6-torches-8","title":"8 Fackeln craften","prompts":{"de":["mach 8 fackeln"],"en":["craft 8 torches"]},
     "start_inventory":{"minecraft:coal":2,"minecraft:oak_log":1},"checks":[{"type":"gained","item":"minecraft:torch","min":8}],"timeout_s":300},
    {"id":"B7-wood-under-attack","title":"10 Holz, Zombie greift an","prompts":{"de":["hol 10 holz"],"en":["get 10 wood"]},
     "start_inventory":{"minecraft:wooden_sword":1},
     "setup":["difficulty normal","scoreboard objectives remove bench_zk","scoreboard objectives add bench_zk minecraft.killed:minecraft.zombie",
              "execute at @p[name={bot}] run summon minecraft:zombie ~6 ~ ~6 {PersistenceRequired:1b}"],
     "checks":[{"type":"gained_tag","tag":"#minecraft:logs","min":10},{"type":"score","objective":"bench_zk","min":1},{"type":"alive"}],"timeout_s":900},
    {"id":"B8-stone-pickaxe","title":"Steinspitzhacke aus dem Nichts","prompts":{"de":["bau dir eine steinspitzhacke"],"en":["make a stone pickaxe"]},
     "start_inventory":{},"checks":[{"type":"gained","item":"minecraft:stone_pickaxe","min":1}],"timeout_s":1200}]
   ```
   `gained_tag` zählt alle Items eines Tags. Die Tag-Liste für `#minecraft:logs` steht im Skript als
   Konstante (alle `*_log`/`*_wood`, auch `stripped_*`), weil RCON keine Tags auflöst.
   `alive` heißt: `aibrain status` meldet den Bot, und kein Tod steht im Log seit dem Start.
   Das Setup läuft nach `aibrain spawn` und `reset_inventory()` (wie in `lab.py`). `{bot}` wird
   durch den Bot-Namen ersetzt.
8. **`scripts/bench.py`** (neu). Es importiert die Helfer aus `lab.py` (`cmd`, `inventory`,
   `reset_inventory`, `position`, `bot_status`, `wait_for_agent`, `append_run`, Lock).
   - `--task B1-wood-10|all`, `--reps 5`, `--variant A` (heute nur A; TOK-8 erweitert),
     `--lang de|en|mix` (bei `mix` abwechselnd), `--reset template|none` (OPS-1, falls vorhanden).
   - Startpunkte: Ohne OPS-1 rotiert das Skript durch `config/bench/starts.json` (≥ 10 Punkte nahe
     Bäumen, festes `tp` vor jedem Lauf). Gefällte Bäume verändern die Welt, darum zählt jeder
     Startpunkt nur einmal pro Variante und Wiederholung (?). Mit OPS-1 wird die Welt vor jedem Lauf
     zurückgesetzt.
   - Je Lauf: `aibrain usage tag <id> <rep> <variant>`, dann `aibrain task <prompt>`, dann warten.
     Danach prüfen und `aibrain usage` lesen. Datensatz für `state/runs.jsonl`:
     ```json
     {"id":"bench-B1-wood-10","kind":"bench","variant":"A","rep":2,"lang":"de","prompt":"hol 10 holz",
      "ts":"2026-12-07T10:18:45","passed":true,"checks":[{"name":"gained_tag #minecraft:logs","ok":true,"detail":"+11"}],
      "usage":{…Zeile aus usage.jsonl…},"duration_s":221.4,"commit":"b4e4f0f","model":"deepseek-chat",
      "start":[12.5,70,-3.5],"world_template":null,"infra":null}
     ```
   - INFRA statt FAIL, wie in `lab.py`: kein API-Key, `model request timed out` (Backlog 17a), Bot
     offline, Welt-Reset fehlgeschlagen. INFRA-Läufe zählen nicht in Quoten.
   - `--report` gibt pro Aufgabe und Variante aus: n, Erfolgsquote mit 95-%-Wilson-Intervall, Median
     und IQR von `llm.calls`, `llm.prompt+completion`, `llm.usd` und `duration_s`, nur über gültige
     Läufe. Ausgabe als Markdown-Tabelle im Format von `docs/EXPERIMENTS.md` (TOK-8).
9. **Kontrollskript** `scripts/usage_from_log.py` (wie in AI-1 AC3 genannt): summiert die
   `LLM usage`-Logzeilen je `task` und vergleicht sie mit `usage.jsonl`. Mit `--reprice <config>`
   rechnet es Kosten mit anderen Preisen neu.
10. **Baseline**: `bench.py --task all --reps 5 --variant A --lang mix`. Das Ergebnis kommt als
   „E-000 Baseline" in `docs/EXPERIMENTS.md`. Die Spalte „Kosten" in `docs/PROGRESS.md` übernimmt
   AI-1 Schritt 9.

## Akzeptanzkriterien
- [x] AC1 `./gradlew test`: `UsageMeterTest` prüft Summen, Phasen, Kostenformel (Abweichung
  < 1e-9 gegen handgerechnete Werte) und die Schätzung ohne `usage` (`estimated=true`).
  `UsageParseTest` deckt DeepSeek-Antworten mit und ohne Cache-Felder ab.
  — belegt 2026-12-08 02:10: `./gradlew test` + `scripts/check.sh --quick` grün (93 Java-Tests,
  47 Python-Tests).
- [x] AC2 Nach einer Aufgabe über `/aibrain task` enthält `usage.jsonl` genau eine neue Zeile, die
  `docs/schemas/usage.schema.json` erfüllt (Prüfung mit `python3 -m jsonschema` oder einem
  Minimalvalidator in `scripts/test_usage_schema.py`).
  — belegt: Lauf `20261208-010614-3481` (`warte 5 sekunden…`) → eine Zeile, `calls=2`,
  `usd=0.00193554`; `scripts/test_usage_schema.py` prüft alle Zeilen gegen das Schema.
- [x] AC3 `scripts/usage_from_log.py` findet für 5 beliebige Aufgaben dieselbe Summe
  `prompt+completion` wie `usage.jsonl` (Abweichung 0) und dieselbe Zahl Calls.
  — belegt 2026-12-08 02:46: `--last 5` → 5 Aufgaben, 0 Abweichungen
  (`scratch/ac3_usage_from_log.txt`, u. a. 200/200 Calls und 3.912.394 Tokens bei `20261208-022813-0a5e`).
- [x] AC4 `bench.py --task all --reps 5 --variant A` erzeugt 40 Datensätze `kind:"bench"`, davon
  ≤ 4 INFRA. Jeder gültige Datensatz hat `passed`, `checks`, `usage.llm.calls`,
  `usage.llm.usd` und `duration_s`.
  — belegt 2026-12-08 04:08–04:18: **40 gültige** Datensätze, 3 INFRA (2× `Connection reset`,
  1× `HTTP 503 service is too busy`; mit dem erweiterten `classify_infra` neu bewertet und mit
  `--resume` nachgespielt). Feldprüfung: 40/40 vollständig.
- [x] AC5 Erfolg wird nur aus RCON/NBT/Scoreboard abgeleitet. Ein Test mit absichtlich leerem Lauf
  (`aibrain stop` direkt nach Start) ergibt `passed:false` für B1, auch wenn die Agentenantwort
  „done" lautet.
  — belegt: `--stop-after 3` → `passed:false`, `gained_tag #minecraft:logs +0` (Datensatz
  `2026-12-08T01:06:51`, in `runs.jsonl` als `control:true` markiert und aus dem Bericht gefiltert).
- [x] AC6 `docs/EXPERIMENTS.md` enthält die Baseline-Tabelle (8 Aufgaben × Variante A) mit
  Erfolgsquote, Median Calls, Median Tokens, Median USD und Median Dauer.
  — belegt: Abschnitt E-000 zwischen den Auto-Markern, erzeugt aus `scripts/bench.py --report`.
- [x] AC7 Laufzeit-Overhead des Zählers: < 1 ms je LLM-Aufruf (gemessen im Unit-Test über
  10.000 `addLlm`-Aufrufe < 50 ms).
  — belegt im Test `countingOverheadStaysBelowOneMillisecondPerCall` (grün).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/UsageMeterTest.java`, `UsageParseTest.java`;
  `scripts/test_bench.py` (Prüftypen `gained`, `gained_tag`, `score`, `alive` gegen gemockte
  RCON-Antworten; Wilson-Intervall gegen Referenzwerte; INFRA-Erkennung).
- **Live:** Server mit API-Key starten; `python3 scripts/bench.py --task B6-torches-8 --reps 2`;
  `python3 scripts/rcon.py "aibrain usage"`; `python3 scripts/usage_from_log.py --last 2`;
  danach die volle Baseline mit `--reps 5`, `python3 scripts/bench.py --report`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Zähler im Mod plus eigenes `bench.py` mit 8 Kurzaufgaben | misst genau, was der Mod schickt; kurze Aufgaben machen Unterschiede sichtbar; Wiederholungen möglich | eigener Code; Weltabhängigkeit ohne OPS-1 | jetzt |
| B Nur Proxy-Messung (z. B. LiteLLM oder mitmproxy vor der API) | kein Mod-Code | keine Zuordnung zu Aufgabe, Phase und Skill; zusätzlicher Dienst | wenn der Mod nicht angefasst werden darf |
| C Kosten nur aus Rechnungen/Dashboard des Anbieters | amtliche Zahl | nur Tagessummen, keine Aufgabe | zur monatlichen Plausibilitätsprüfung |
| D Labor-Szenarien statt Benchmark | existiert schon | mehrstufig, selten wiederholt, schlecht vergleichbar | für Fähigkeitsbreite, nicht für Kosten |

**Was wäre, wenn …**
- … der Anbieter kein `usage` liefert (z. B. lokales Ollama) → Schätzung `chars/3.5`, Feld
  `estimated:true`. `bench.py --report` markiert solche Zahlen mit `~`.
- … ein Baum im Startbereich nach dem ersten Lauf fehlt → `starts.json` rotiert. Fehlen Bäume im
  Radius 32 (Vorabprüfung per `execute if block` auf eine Liste bekannter Stammpositionen), wird der
  Lauf INFRA `start area depleted`. Dauerhafte Lösung: OPS-1.
- … ein Zombie in B1 (Peaceful) erscheint → nicht möglich, B1 setzt `difficulty peaceful`. Angriff
  während des Holzfällens misst gezielt B7.
- … das Modell mitten im Lauf in eine Zeitüberschreitung läuft → INFRA (Backlog 17a). Die bis dahin
  verbrauchten Tokens bleiben in `usage.jsonl` (`outcome:"FAIL"`, `detail:"model request timed out"`),
  damit die Kostenstatistik sie in einer eigenen Spalte „verbrannt" zeigen kann.
- … die Preise sich ändern → `usage_from_log.py --reprice`. Die Rohzahlen bleiben gültig.

## Risiken und offene Fragen
- Startpunkte ohne OPS-1 sind nicht gleichwertig (Entfernung zum Baum, Gelände). Darum mindestens
  5 Wiederholungen und Mediane statt Mittelwerte.
- Prompt-Länge und Kosten der Baseline sind bisher geschätzt (?). Erst AC6 liefert echte Zahlen.
- Ob `deepseek-chat` derzeit im Denkmodus läuft und Reasoning-Tokens berechnet werden, ist offen
  (siehe AI-1) (?). Der Zähler erfasst `reasoning` getrennt.
- WEB-6 (Kosten im Dashboard) liest `usage.jsonl` bzw. `/aibrain usage`. Dieses Format darf nach
  der ersten Baseline nur abwärtskompatibel wachsen (`schema` hochzählen).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
