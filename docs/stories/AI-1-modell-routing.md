# AI-1 · Modell-Routing: kleines Modell für Routine, großes für Planung und Fehleranalyse

| Feld | Wert |
|---|---|
| **Epic** | AI — KI und Lernen |
| **Priorität** | P1 |
| **Horizont** | H2 (siehe `docs/VISION.md` §7: „Modell-Routing" ist H2-Ziel) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | TOK-1 (Token-/Kostenmessung). Ist TOK-1 noch nicht umgesetzt, liefern die Schritte 4–5 dieser Story die nötige Minimalzählung im TOK-1-Format. TOK-6 (Decision Models) und TOK-7 (Kontext-Diät) senken die Zahl der LLM-Aufrufe bzw. Token; AI-1 entscheidet nur, **welches** Modell die verbleibenden Aufrufe bekommt |
| **Quelle** | VISION „Getroffene Entscheidungen" (Technik: Modell-Routing; KI-Kosten: Abo inklusive), VISION §4 Preismodell, §5 Technik, §10 Frage 3; TODO P2 „Kosten"; BACKLOG 17 (`model request timed out`) |
| **Status** | offen |

## User Story
Als Projektinhaber möchte ich, dass der Agent Routineschritte mit einem kleinen, günstigen
Modell und nur Planung und Fehleranalyse mit einem großen Modell erledigt, damit eine
Spielstunde mit dem Companion in ein Abo mit Fair-Use-Grenze passt, ohne dass die
Erfolgsquote im Labor sinkt.

## Ausgangslage (Ist-Zustand)
- `src/main/java/gg/kai/aibrain/agent/LlmClient.java` sendet jede Anfrage mit genau einem Modell:
  `AIBrainConfig.model()` (Default `deepseek-chat`, `config/aibrain.json` → `llm.model`). Es gibt
  keine zweite Modellstufe, keinen Fallback und kein `thinking`-Feld.
- `AgentController.sendRequest()` ruft `CLIENT.chat(messages, REGISTRY.schemas())` für **jeden**
  Schritt auf, egal ob der Agent nur `inventory` liest oder nach drei Fehlschlägen neu planen muss.
- `LlmClient.chat()` liefert das Antwort-JSON zurück; das Feld `usage` wird **nirgends gelesen**
  (`grep -rn "usage\|prompt_tokens" src/main` → kein Treffer). Kosten pro Aufgabe sind unbekannt
  (VISION §10 Frage 3 ist deshalb offen).
- Ein Timeout des Modells beendet den ganzen Lauf: `fail("model request timed out")`
  (Beleg: BACKLOG 17, Lauf `bow-from-spider` 2026-12-07 02:41, 158 Schritte verloren).
- Survival-Läufe brauchen bis zu 200 Schritte (`docker/mc-data/config/aibrain.json`:
  `maxSteps: 200`, KNOWN_ISSUES #7). Jeder Schritt schickt Systemprompt + bis zu 40 Nachrichten
  (`maxHistoryMessages`). Das ist der Kostentreiber.
- Anbieterstand 2026-12-07 (abgerufen auf api-docs.deepseek.com): gültige Modellnamen sind
  `deepseek-flash` (DeepSeek-V4.1-Flash) und `deepseek-v4-pro`; beide unterstützen Tool-Calls.
  Preise je 1 M Token (Peak): Flash Input-Cache-Hit 0,006 $, Miss 0,30 $, Output 1,20 $; Pro
  0,044 $ / 1,32 $ / 3,96 $. Außerhalb der Peak-Zeiten die Hälfte. Wichtig: **Ohne `thinking`-
  bzw. `reasoning_effort`-Feld ist der Denkmodus standardmäßig an.** Ob der im Projekt genutzte
  Name `deepseek-chat` noch ein akzeptierter Alias ist und welchem Modus er entspricht, steht dort
  nicht (?) — die Läufe vom 2026-12-07 06:42 funktionierten damit.
- `usage` enthält laut API-Referenz `prompt_tokens`, `completion_tokens`, `total_tokens`,
  `prompt_cache_hit_tokens`, `prompt_cache_miss_tokens`, optional
  `completion_tokens_details.reasoning_tokens`.

## Ziel (Soll-Zustand)
- Pro LLM-Aufruf entscheidet ein deterministischer `ModelRouter`, welche Stufe (`small` oder
  `large`) antwortet. Regeln sind konfigurierbar und unit-getestet.
- Jede Antwort wird gezählt (Token, Cache-Treffer, Reasoning-Token, Kosten, Latenz, Stufe). Pro
  Aufgabe gibt es eine Kostenzeile, die das Labor in `state/runs.jsonl` übernimmt.
- Fällt ein Modell aus (Timeout, 429, 5xx), springt der Router einmal auf die andere Stufe, statt
  den Lauf zu beenden.
- Optionales Budget pro Aufgabe: Wird es überschritten, arbeitet der Agent nur noch mit `small`
  und bricht beim harten Limit ehrlich mit `budget exceeded` ab.
- Ohne `llm.routing` in der Config verhält sich alles exakt wie heute (ein Modell).

## Umsetzung
1. **Config erweitern** (`config/AIBrainConfig.java`). Neuer optionaler Block `llm.routing`;
   Defaults werden **nicht** automatisch geschrieben (bestehende Installationen bleiben auf einem
   Modell). Neue Getter: `routingEnabled()`, `tier(String name)` → `ModelTier`, `routingRules()`.
   Schema:
   ```json
   {
     "llm": {
       "baseUrl": "https://api.deepseek.com",
       "model": "deepseek-chat",
       "routing": {
         "enabled": true,
         "tiers": {
           "small": {
             "model": "deepseek-flash",
             "baseUrl": null,
             "apiKeyEnv": null,
             "maxTokens": 1024,
             "temperature": 0.2,
             "thinking": "disabled",
             "timeoutSeconds": 60,
             "price": { "currency": "USD", "perMillion": { "inputHit": 0.006, "inputMiss": 0.30, "output": 1.20 } }
           },
           "large": {
             "model": "deepseek-v4-pro",
             "maxTokens": 4096,
             "temperature": 0.2,
             "thinking": "enabled",
             "timeoutSeconds": 120,
             "price": { "currency": "USD", "perMillion": { "inputHit": 0.044, "inputMiss": 1.32, "output": 3.96 } }
           }
         },
         "rules": {
           "planningSteps": 1,
           "escalateAfterToolErrors": 2,
           "escalateOnRepeat": 2,
           "escalateAfterDeath": true,
           "stayLargeSteps": 2,
           "largeRoles": ["plan", "diagnose", "reflect", "research_digest"],
           "smallRoles": ["act", "summarize_skill", "chat"]
         },
         "fallback": { "onTimeout": "other", "onHttp429": "other", "onHttp5xx": "other", "maxSwitchesPerTask": 6 },
         "budget": { "softUsdPerTask": 0.05, "hardUsdPerTask": 0.20 }
       }
     }
   }
   ```
   `baseUrl`/`apiKeyEnv` `null` heißt: vom obersten `llm`-Block erben. So kann `large` später bei
   einem anderen OpenAI-kompatiblen Anbieter liegen. Preise sind **Konfiguration**, nie Code
   (Preise ändern sich; obige Zahlen sind die Peak-Preise vom 2026-12-07, Quelle unten).
2. **`agent/ModelTier.java`** (neu, `record`): `name, model, baseUrl, apiKey, maxTokens,
   temperature, thinking ("enabled"|"disabled"|null), timeoutSeconds, Price price`.
   `record Price(String currency, double inputHit, double inputMiss, double output)` mit
   `double cost(Usage u)` = `(hit*inputHit + miss*inputMiss + completion*output) / 1e6`.
3. **`agent/ModelRouter.java`** (neu, reine Funktion, keine Minecraft-Klassen → unit-testbar):
   ```java
   public enum Role { PLAN, ACT, DIAGNOSE, REFLECT, RESEARCH_DIGEST, SUMMARIZE_SKILL, CHAT }
   public record RouterState(int step, int consecutiveToolErrors, int sameCallCount,
                             boolean diedSinceLastRequest, int largeStepsLeft,
                             double spentUsd, Role explicitRole) {}
   public record Route(String tier, Role role, String reason) {}
   public static Route choose(RouterState s, RoutingRules r);
   ```
   Entscheidungsreihenfolge (erste zutreffende Regel gewinnt; `reason` landet im Log):
   1. `spentUsd >= budget.hardUsdPerTask` → kein Aufruf, Controller ruft `fail("budget exceeded …")`.
   2. `explicitRole != null` (z. B. `REFLECT` aus AI-4) → Stufe aus `largeRoles`/`smallRoles`.
   3. `spentUsd >= budget.softUsdPerTask` → `small` (Grund `budget_soft`).
   4. `step <= planningSteps` → `large` (`PLAN`).
   5. `diedSinceLastRequest && escalateAfterDeath` → `large` (`DIAGNOSE`).
   6. `consecutiveToolErrors >= escalateAfterToolErrors` → `large` (`DIAGNOSE`).
   7. `sameCallCount >= escalateOnRepeat` → `large` (`DIAGNOSE`), vor der Schleifen-Abbruchgrenze 4.
   8. `largeStepsLeft > 0` → `large` (Hysterese, verhindert Pendeln).
   9. sonst `small` (`ACT`).
   Nach jeder `large`-Entscheidung aus Regel 4–7 setzt der Controller `largeStepsLeft = stayLargeSteps`.
4. **`LlmClient.chat(...)` erweitern**: neue Überladung
   `CompletableFuture<LlmResponse> chat(ModelTier tier, JsonArray messages, JsonArray tools)`.
   - Body: `model`, `max_tokens`, `temperature` aus dem Tier; wenn `thinking != null`:
     `"thinking": {"type": "enabled"|"disabled"}` (DeepSeek-Format; bei anderen Anbietern nur
     senden, wenn `tier.thinking` gesetzt ist).
   - `record LlmResponse(JsonObject raw, Usage usage, long latencyMs, String tier, String model)`;
     `record Usage(int prompt, int completion, int cacheHit, int cacheMiss, int reasoning)`.
     Fehlende Felder → 0; fehlt `usage` komplett → Schätzung `chars/3.5` mit `estimated=true`.
   - Fehlerklasse unterscheiden: `LlmException(kind = TIMEOUT|HTTP_429|HTTP_5XX|HTTP_4XX|PARSE, status)`.
   - Die alte Methode `chat(messages, tools)` bleibt und baut einen Tier aus `llm.*`.
5. **Zählung über TOK-1, nur um `tier` erweitern.** `agent/UsageMeter.java`,
   `config/aibrain/telemetry/usage.jsonl`, `docs/schemas/usage.schema.json` und `/aibrain usage`
   kommen aus TOK-1 und werden hier **nicht** neu gebaut. Diese Story ergänzt nur:
   - `UsageMeter.addLlm(Phase phase, String model, Usage usage, long latencyMs)` bekommt den
     Parameter `String tier` (Überladung; ohne Routing `"default"`).
   - Die Phase aus TOK-1 und die Rolle aus `ModelRouter.Role` sind verschiedene Achsen: Phase =
     *wo* im Ablauf (z. B. `LOOP`, `REPAIR`), Rolle/Tier = *welches Modell*. Beide werden geloggt.
   - In der `usage.jsonl`-Zeile (TOK-1-Format) kommen drei Felder dazu:
     ```json
     "tiers": {"small": {"calls": 31, "prompt": 402113, "completion": 5120, "cacheHit": 350000,
                         "cacheMiss": 52113, "reasoning": 0, "usd": 0.0251, "latencyMs": 61000},
               "large": {"calls": 6, "prompt": 88000, "completion": 3900, "cacheHit": 60000,
                         "cacheMiss": 28000, "reasoning": 2100, "usd": 0.0549, "latencyMs": 42000}},
     "switches":  [{"step": 1, "tier": "large", "reason": "plan"}],
     "fallbacks": [{"step": 14, "from": "small", "to": "large", "error": "TIMEOUT"}]
     ```
     `docs/schemas/usage.schema.json` entsprechend um diese optionalen Felder erweitern.
   - Preise: TOK-1 liest `llm.price`; bei aktivem Routing gilt `llm.routing.tiers.<tier>.price`
     (gleiches Format).
   - `task_id` (`yyyyMMdd-HHmmss-<4 hex>`) erzeugt TOK-1 in `AgentController.submit()`; AI-3
     (Trace) nutzt dieselbe Id. Ist TOK-1 noch nicht umgesetzt, wird genau dieser Teil von TOK-1
     (Schritte zu `Usage`, `UsageMeter`, `usage.jsonl`) zuerst gebaut, nicht eine zweite Variante.
6. **`AgentController` anpassen**:
   - Neue Felder `consecutiveToolErrors`, `largeStepsLeft`, `diedSinceLastRequest`, `meter`,
     `currentRoute`, `switchesThisTask`.
   - `appendToolResult(...)`: `ok` aus dem Ergebnis-JSON lesen (erste Zeile vor `\nstate:`);
     `ok:false` → `consecutiveToolErrors++`, sonst `= 0`.
   - `sendRequest()`: `Route r = ModelRouter.choose(state, rules)`; Log
     `LLM route step={} tier={} model={} reason={}`; `pending = CLIENT.chat(tier(r.tier()), …)`;
     `requestDeadline` aus `tier.timeoutSeconds + 15`.
   - Im `THINKING`-Zweig von `tick()`: Bei `LlmException` mit `kind ∈ fallback` und
     `switchesThisTask < maxSwitchesPerTask` **einmal** dieselbe Anfrage an die andere Stufe
     schicken (`step` nicht erhöhen), Fallback in `meter` protokollieren. Erst wenn auch die
     zweite Stufe scheitert: `fail(...)` wie heute. `HTTP_4XX` mit „model" im Text → Routing für
     diese Aufgabe deaktivieren, Fehler loggen, mit `llm.model` weiter.
   - Nach jeder Antwort `meter.addLlm(phase, model, usage, latency, tier)` (TOK-1-Zähler);
     `/aibrain agent` zeigt zusätzlich `small/large=<a>/<b>`.
   - **Prompt-Cache schützen:** Systemprompt und injizierte Blöcke (Skills, Playbooks, Mods) werden
     einmal pro Aufgabe gebaut und danach nicht mehr verändert, damit der Präfix-Cache des
     Anbieters greift (messbar über `prompt_cache_hit_tokens`). Kürzen von Verlauf und
     Tool-Ergebnissen ist Sache von TOK-7, nicht dieser Story.
7. **Reasoning-Inhalt:** Antworten im Denkmodus können `reasoning_content` enthalten. Heute
   übernimmt `handleResponse()` nur `content` und `tool_calls`. Vor der Umsetzung prüfen, ob
   DeepSeek bei Tool-Calls im Denkmodus verlangt, dass `reasoning_content` in Folgeanfragen
   zurückgeschickt wird (?). Falls ja: nur für den jeweils letzten Assistant-Turn mitsenden.
8. **RCON-Befehl**: `/aibrain usage` und `/aibrain usage live` liefert TOK-1; hier nichts Neues.
9. **Labor** (`scripts/lab.py`): Das Übernehmen von `aibrain usage` in den Lauf-Datensatz
   (`"usage": {...}`) liefert TOK-1. Neu in dieser Story: `--compare-routing <id> --runs 3` spielt ein
   Szenario je dreimal mit `routing.enabled=false` (nur `large`) und `true` und schreibt eine
   Vergleichstabelle (Pass-Quote, Schritte, Token, USD) nach stdout. `write_progress()` ergänzt
   eine Spalte „Kosten (USD)" je Szenario (Median der letzten 3 gültigen Läufe).
10. **Doku**: `docs/HANDOVER.md` §5 (Config-Block), `docs/LEARNINGS.md` (gemessene Ersparnis).

## Akzeptanzkriterien
- [ ] AC1 `./gradlew test`: `ModelRouterTest` deckt alle 9 Regeln, die Hysterese und die
  Reihenfolge ab (mindestens 12 Fälle), `UsageMeterTierTest` prüft die Summen je Tier und die
  Kostenformel mit Tier-Preisen gegen handgerechnete Werte (Abweichung < 1e-9). Die Grundzählung
  testet TOK-1.
- [ ] AC2 Ohne `llm.routing` ist der HTTP-Body identisch zu heute (Unit-Test vergleicht das
  serialisierte JSON mit einem Golden-File).
- [ ] AC3 Lauf `torch-light` mit Routing: `state/runs.jsonl` enthält `usage.tiers.small.calls` und
  `usage.tiers.large.calls` (TOK-1-Datensatz); `small.calls / (small.calls + large.calls) ≥ 0.6`;
  die Summe über alle Tiers stimmt mit der Summe der Logzeilen `LLM usage task=…` (TOK-1) überein.
- [ ] AC4 Vergleich `lab.py --compare-routing` auf `wood-to-sword`, `torch-light`,
  `furnace-smelt` (je 3 Läufe pro Variante): Pass-Quote mit Routing ≥ Pass-Quote ohne Routing
  minus 1 Lauf, **und** Median-USD pro bestandenem Lauf mindestens 30 % niedriger (?) (Schwelle
  nach den ersten Messungen mit dem Projektinhaber festlegen). Bestanden heißt: Weltprüfung per
  RCON/NBT, nicht Agentenantwort.
- [ ] AC5 Fallback: Mit einem absichtlich falschen `small.baseUrl` (z. B. `http://127.0.0.1:9`)
  läuft `torch-light` trotzdem zu Ende; das Serverlog zeigt `fallback from=small to=large`, und
  `usage.jsonl` hat `fallbacks` ≥ 1. Kein `FAIL agent: model call failed`.
- [ ] AC6 Budget: Mit `hardUsdPerTask: 0.001` endet ein Lauf mit `FAIL agent: budget exceeded`
  bevor `usage.total.usd` 0,002 übersteigt (aus `usage.jsonl`).
- [ ] AC7 Cache: Im Lauf aus AC3 ist `cacheHit / prompt ≥ 0.5` (?) über alle Aufrufe ab Schritt 3
  (zeigt, dass der stabile Präfix wirkt).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/ModelRouterTest.java`,
  `UsageMeterTierTest.java`, `LlmClientBodyTest.java` (Body-Golden-Files für ohne Routing, `small`,
  `large` mit `thinking`), `AgentControllerRoutingTest.java` für `buildRequest` +
  Fehlerzähler (die statische Hilfsmethode wie `onMissingBot` testbar herausziehen).
- **Unit Python:** `scripts/test_compare_routing.py` (Vergleichstabelle aus Fixture-Datensätzen).
- **Live:** `python3 scripts/lab.py --compare-routing torch-light --runs 3`; danach
  `python3 scripts/lab.py --status`; `tail -3 docker/mc-data/config/aibrain/telemetry/usage.jsonl` (Feld `tiers`);
  Fallback-Test mit kaputtem `small.baseUrl`; Budget-Test mit `hardUsdPerTask: 0.001`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Regelbasierter Router mit Eskalation bei Fehlern (empfohlen) | deterministisch, testbar, keine Extra-Aufrufe, Gründe im Log | Regeln müssen gepflegt werden, erkennt „schwierige" Schritte nur an Symptomen | jetzt; Daten für spätere Verfeinerung sammeln |
| B Kaskade nach FrugalGPT (erst klein, bei unsicherer Antwort groß) | spart viel, wenn Kleinmodell meist reicht | braucht ein Vertrauensmaß; bei Tool-Calls schwer zu bewerten; doppelte Latenz bei Eskalation | wenn A zu oft unnötig `large` nutzt |
| C Gelernter Router (RouteLLM, Präferenzdaten) | beste Kosten/Qualität laut Paper | braucht Trainingsdaten aus vielen Läufen, eigener Klassifikator, Betrieb | ab H3, wenn `usage.jsonl` + Laborergebnisse tausende Schritte enthalten |
| D Nur ein günstiges Modell, kein Routing | einfachste Lösung | Planung/Fehleranalyse vermutlich schlechter (?), Ziel aus VISION verfehlt | als Baseline in `--compare-routing` |
| E Planer/Ausführer-Trennung (großes Modell schreibt Plan, kleines führt aus) | sauberes Rollenmodell | größerer Umbau des Loops; Plan veraltet bei Weltänderungen | als Ausbau von A, wenn AI-5-Skills reif sind; das Zielbild „LLM übersetzt nur, Code führt aus" beschreibt TOK-4 |

**Was wäre, wenn …**
- … das kleine Modell keine Tool-Calls zuverlässig erzeugt (leere `tool_calls`, kaputtes JSON)
  → `handleResponse` zählt „kein Tool-Call ohne `finish`" als Fehler, erhöht
  `consecutiveToolErrors`; nach 2 Fällen eskaliert der Router. Im Labor sichtbar als
  `switches` mit Grund `diagnose`.
- … der Anbieter Preise ändert → nur `price` in der Config anpassen; `usage.jsonl` speichert die
  Token roh, Kosten lassen sich aus den Rohwerten neu berechnen (Werkzeug dafür in TOK-1 (?)).
- … `deepseek-chat` abgeschaltet wird → Routing deckt das ab, weil Tiers eigene Modellnamen haben;
  ohne Routing schlägt der Lauf mit HTTP 4xx fehl, das Log nennt den Modellnamen. Default in
  `AIBrainConfig.DEFAULT_MODEL` dann auf `deepseek-flash` ändern (?).
- … beide Stufen gleichzeitig ausfallen → nach je einem Versuch `fail("model call failed: …")`
  wie heute; `lab.py` behandelt das als INFRA (BACKLOG 17a).
- … der Denkmodus die Latenz über das `actionDeadline`/`requestDeadline` treibt →
  `timeoutSeconds` pro Tier; `large` bekommt 120 s, `small` 60 s; Fallback greift.
- … der Prompt-Cache trotz stabilem Präfix nicht trifft → AC7 schlägt fehl; prüfen, ob die
  Reihenfolge der Tool-Schemas stabil ist (`LinkedHashMap` in `ToolRegistry`, ja) und ob
  Zeitstempel im Systemprompt stehen.

## Risiken und offene Fragen
- Ob `reasoning_content` bei Tool-Calls zurückgeschickt werden muss (?) — vor Schritt 4 klären.
- Die Schwellen in AC4/AC7 sind Vorschläge (?); erst messen, dann festschreiben.
- Messbarkeit leidet unter nicht reproduzierbaren Welten (KNOWN_ISSUES #10, TODO P1-5): drei
  Läufe pro Variante sind das Minimum, besser auf OPS-1 warten. Für den Vergleich eignet sich das
  Benchmark-Set aus TOK-1.
- Bestenliste (VISION §6, OPS-5) braucht dieselben Zahlen: `usage.jsonl` mit `tiers` ist die Quelle; Anzeige der Kosten in der Web-Konsole: WEB-3.
- Offene Entscheidung: Welche Anbieter dürfen genutzt werden (nur DeepSeek oder auch andere)?
  Datenschutz der Chat-Inhalte bei Companion-Betrieb.

**Quellen:** DeepSeek API-Doku, Modelle und Preise <https://api-docs.deepseek.com/quick_start/pricing>
und Chat-Completion-Referenz <https://api-docs.deepseek.com/api/create-chat-completion> (beide
abgerufen 2026-12-07); FrugalGPT, Chen et al. 2023, arXiv:2305.05176; RouteLLM, Ong et al. 2024,
arXiv:2406.18665.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
