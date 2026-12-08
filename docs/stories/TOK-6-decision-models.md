# TOK-6 · Experiment: Decision Models als „System 1"-Auswahl unter aufgezählten Optionen

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P2 (Experiment) |
| **Horizont** | H2 (Messung), Einsatz frühestens nach positivem TOK-8-Ergebnis |
| **Aufwand** | L (3–5 Tage): M Client und Adapter, M Datensätze und Messung |
| **Abhängig von** | TOK-1 (Messung), TOK-2 (Skills als Optionen), TOK-3 (Reflex-Entscheidung als Vergleich), TOK-5 (Regeln als Vergleich, Slot-Extraktion), TOK-8 (Auswertung) |
| **Quelle** | Auftrag des Projektinhabers (Decision Models ausprobieren); Recherche 2026-12-07 (Quellen unten) |
| **Status** | offen — **recherchiert, nicht implementiert (2026-12-08)** |

## Stand 2026-12-08 (geprüft)

- Recherche vollständig (Tabelle unten, Quellen vom 2026-12-07): Preise und Lizenzen stehen,
  offene `(?)` sind markiert.
- **Kein Decision-Provider im Code:** `grep -ri systemone src scripts` → nichts; `docs/EXPERIMENTS.md`
  führt in E-000 ausdrücklich „kein Decision-Provider".
- **Kein Experiment gelaufen.** E-000 ist die LLM-Baseline (40 Läufe, 90 % Erfolg, 0,0327 USD
  pro Erfolg); ein Decision-Model-Vergleich existiert nicht.
- **Blockiert durch:** TOK-3 (Reflexe als Vergleich), TOK-5 (Regel-Parser), TOK-8 (Auswertung).
  TOK-1 ist fertig, TOK-2 in Arbeit.
- **Empfohlener nächster Schritt (E-001, klein):** 30 aufgezeichnete Entscheidungszustände aus
  E-000 nehmen, Optionen in zufälliger Reihenfolge stellen und drei Wege vergleichen:
  Regeln (TOK-5) · DeepSeek-Tool-Call · Microsoft Decision-1 über OpenRouter
  (0,042 $/1 M Input, kein lokales Modell nötig). Metrik: Übereinstimmung mit der Aktion, die
  im Erfolgslauf gewählt wurde, plus Kosten und Latenz. Lokale Modelle (Strands 2B, Liquid d1-3B)
  erst danach, weil sie CPU/GPU und Download brauchen.
- **Fallstrick aus der Forschung:** Decision Models wählen die hervorgehobene Default-Option in
  97,5–99,9 % der Fälle. Im Test Optionen mischen und die Position protokollieren, sonst misst
  man die Reihenfolge, nicht die Entscheidung.

## API-Probe 2026-12-08 (verifiziert)

- **Zugang:** `OPENROUTER_API_KEY` vorhanden; `POST https://openrouter.ai/api/alpha/decisions`
  antwortet **HTTP 200** mit `model: microsoft/microsoft-decision-1-20261009` (Provider Azure).
- **Guthaben:** `/api/v1/credits` meldet `total_credits 60`, `total_usage 60.1964` → **rechnerisch
  −0,20 USD**; `/api/v1/key` meldet dagegen `limit 10`, `limit_remaining 10` (Key-Budget).
  Kleine Calls gehen durch, großer Puffer ist nicht garantiert → vor E-001 aufladen oder
  Budget beobachten.
- **Kosten/Latenz (gemessen):** 76 Input-Tokens → 1 Output-Token, **0,0000032 USD**,
  **398 ms** pro Entscheidung. 100 Entscheidungen kosten damit ~0,0003 USD.
- **Funktionierendes Schema** (die Doku verschweigt es, `questions` ist ein **Objekt**, jede
  Frage braucht `criteria` als **Alternativen-Map**, nicht `options`):

```json
{"model":"microsoft/microsoft-decision-1",
 "state":"Bot hat 3 Holz, ein Zombie ist 4 Bloecke entfernt, HP 20.",
 "questions":{"next":{"type":"choice",
   "criteria":{"weiter holz faellen":"sammelt Ressourcen, ignoriert Gefahr",
               "zombie angreifen":"beseitigt Gefahr, kostet Zeit",
               "weglaufen":"vermeidet Schaden, kein Fortschritt"}}}}
```

Antwort: `answers.next.choice = "weglaufen"`, `probabilities {weglaufen .468, zombie angreifen .413,
weiter holz faellen .118}`, `confidence .202`. Antwort ist eine der Criteria-Keys.

## CEO-Entscheidung 2026-12-08

> „Passt, wenn du es später testest in der Story, dann und sinnvoll in unseren Agent
> einbindest, um Kosten zu sparen."

Daraus die Einbindungsregeln (gelten zusätzlich zu E-001):

1. **Nur aufgezählte Entscheidungen:** Tool-/Skill-Auswahl, Reflex (kämpfen/fliehen/essen),
   Zielwahl. Nie freie Planung, nie Text, nie Mengen (die kommen aus Regeln/TOK-5).
2. **Zuerst Shadow-Modus:** Das Decision Model entscheidet mit, gehandelt wird weiter nach
   LLM/Regeln; Übereinstimmung, Kosten und Latenz werden protokolliert. Kein Eingriff ohne
   E-001-Ergebnis.
3. **Regeln bleiben vorrangig** bei Sicherheitsentscheidungen (HP unter Schwelle, Lava,
   Fallhöhe) — unabhängig vom Modell.
4. **Kostenwächter:** aktiv erst, wenn DM-Kosten pro Entscheidung < 10 % der LLM-Kosten
   derselben Entscheidung sind **und** die Übereinstimmung ≥ 90 % liegt (oder E-001 „besser"
   bzw. „gleich" mit Kosten-Vorteil sagt).
5. **Config-Schalter** `decision.provider = none | shadow | active`, A/B je Aufgabe,
   Rollback ohne Deploy.
6. **Ehrliche Erwartung:** Der größte Hebel sind deterministische Skills (TOK-2/TOK-3: 0 Calls),
   nicht das DM. Beispiel „10 Holz": 55 LLM-Calls, davon ~40 reine Optionswahlen; ein DM
   spart dort Cent-Bruchteile, die Skills sparen alles. Deshalb bleibt die Reihenfolge
   TOK-2 → TOK-3 → DM.

## User Story
Als Projektinhaber möchte ich messen, ob sehr günstige Decision Models (Modelle, die keinen Text
erzeugen, sondern unter vorgegebenen Optionen wählen) Entscheidungen wie „welcher Skill?" oder „kämpfen
oder fliehen?" so gut treffen wie Regeln oder ein LLM. Ich will wissen, was sie lokal und per API kosten,
bevor ich sie einbaue.

## Ausgangslage (Ist-Zustand)
- Alle Entscheidungen trifft heute das LLM über Tool-Calls (`AgentController`). Nach TOK-3/TOK-5 gibt es
  Regeln für Reflexe und Absichten. Ein dritter, lernfähiger, aber günstiger Weg fehlt.
- **Recherche-Stand (2026-12-07, Herstellerseiten wo möglich):**
  | Modell | Anbieter | Größe / Lizenz | Zugriff | Preis | Beleg |
  |---|---|---|---|---|---|
  | Strands Decider (2B v1 auf Qwen3.5-2B; neuer: E2B auf Gemma 4, v2) | AWS Strands Labs | ~2B; Repo Apache-2.0, Lizenz der Gewichte je Model Card (?) | lokal: `pip install strands-decider`; `strands-decider serve <hf-id> --port 8000` → `POST /v1/systemone`; läuft auf CPU und Apple Silicon; ~4,5 GB bf16 (2B v1) | 0 (eigene Hardware) | GitHub strands-labs/strands-decider, Blog strandsagents.com: Median ~115 ms RTX 3090, ~153 ms M3 (Herstellerangabe) |
  | Liquid AI d1-3B (Nachfolger d1-2B genannt) | Liquid AI | 3,12B; Lizenz `lfm1.0`, laut Blog nur für Firmen < 10 Mio. $ Umsatz kommerziell frei (?) | lokal: `transformers ≥ 5.14`, `trust_remote_code`, `model.system_one(state, questions)`; vLLM/SGLang/Ollama-Quantisierungen | 0 lokal | HF-Model-Card: 8 ms RTX 4090, 30 ms M5 Pro (Herstellerangabe), Decision Index 0.2.1 = 48,57 |
  | Liquid d1-ultra | Liquid AI | geschlossen | API | 0,042 $/1 M Input (?) | nur Blog-Angabe |
  | Microsoft-Decision-1 | Microsoft | auf Qwen3.5-9B (?), geschlossen | API: OpenRouter `POST https://openrouter.ai/api/alpha/decisions`, `model:"microsoft/microsoft-decision-1"`; Foundry (Jev-kompatibel `/systemone`) (?) | **0,042 $/1 M Input, 0 $ Output** (OpenRouter-Seite) | openrouter.ai/microsoft/microsoft-decision-1; nicht über EU-In-Region-Routing |
  | pplx-decider-v1.2 | Perplexity | 26–27B (Qwen3.8-27B), Apache-2.0 | Gewichte auf HF (Zugriff mit Token, Repo privat/gated); laut Model Card **kein** Inference-Provider; ~52 GiB bf16 | lokal nur mit großer GPU; API-Preis 0,02 $ nur aus Blog (?) | HF-Model-Card; „flash"-Variante dort nicht als eigenes Modell gefunden (?) |
  | OpenAI Decisions API (`gpt-6-luna`) | OpenAI | geschlossen | `POST /v1/decisions`, Beta | 0,10 $/1 M Input (?) | nur dev.to-Artikel, nicht auf Herstellerseite geprüft |
  | TypeSafe Jev 1.14, Cloudflare Clef-flash, Fastino GLiDE u. a. | diverse | meist geschlossen | API (`/v1/systemone`-Format verbreitet) | 0,038–0,15 $/1 M (?) | nur Blog-Übersichten (pinggy.io, datacamp.com) |
- **Gemeinsames Schnittstellenformat** (Strands, Liquid, Perplexity, OpenRouter): Eingabe `state`
  (Text/JSON) und `questions` (je `type` ∈ `choice` | `noul` (Ja/Nein-Wahrscheinlichkeit) | `score`,
  `instructions`, `criteria`). Ausgabe `answers.<id>` mit `choice`, `confidence`, `probabilities` bzw.
  `noul`, dazu `usage.input_tokens` und `output_tokens` 0–1. Es gibt keine freie Textausgabe:
  Mengen und Item-IDs müssen aus einer Optionsliste kommen oder von Regeln (TOK-5) extrahiert werden.
- **Forschung:** *LoopRoute* (arXiv 2611.25363): Ein Decision Model handelt standardmäßig, das LLM
  hilft nur bei erkannten Schleifen. Der Erfolg steigt gegenüber dem reinen Decision Model um 21,0 %
  (ALFWorld), 60,1 % (MapReader) und 30,1 % (TextWorld), bei deutlich weniger API-Kosten als
  LLM-Vollsteuerung. *JevRSI* (2611.22432): Das LLM baut asynchron Prozeduren und Speicher, die
  Eingriffe nehmen mit der Zeit ab (ohne Zahlen im Abstract). *Nudging Decision Models*
  (2611.09264): Decision Models wählen die vorausgewählte Default-Option in 97,5–99,9 % der Läufe.
  Sie sind also **stark anfällig für Reihenfolge und Hervorhebungen**.
- dev.to-Demo (AWS, 12 Anfragen, ~25 Tools): Tool-Vorauswahl per Decision Model senkte die
  Chat-Tokens um etwa zwei Drittel (~56k → ~16k), die Latenz stieg (~1,1 s → ~2,3 s). Die Genauigkeit
  unterschied sich nur um eine Anfrage. Die Stichprobe ist sehr klein.

## Ziel (Soll-Zustand)
- Ein austauschbarer `DecisionClient` mit Adaptern für lokal (Strands `/v1/systemone`, Liquid über
  einen kleinen Python-Wrapper), API (OpenRouter Decisions) und zwei Vergleichsverfahren (Regeln,
  LLM mit Enum-JSON).
- Vier Entscheidungspunkte (D1–D4) mit beschrifteten Datensätzen. Pro Verfahren sind Genauigkeit,
  Kalibrierung, Latenz und Kosten gemessen.
- Pipeline `decision` für TOK-8 Variante D: Decision Model wählt den Skill, Regeln füllen die Slots,
  bei niedriger Sicherheit Fallback auf LLM.

## Umsetzung
1. **Schnittstelle** `agent/decision/DecisionClient.java`:
   ```java
   public record Question(String id, String type, String instructions, Map<String,String> criteria) {}
   public record Answer(String id, String choice, double confidence, Map<String,Double> probabilities, Double noul) {}
   public record DecisionResult(Map<String,Answer> answers, int inputTokens, long latencyMs, double usd, String provider, String model) {}
   public interface DecisionClient { CompletableFuture<DecisionResult> decide(JsonElement state, List<Question> questions); }
   ```
   Implementierungen: `SystemOneHttpClient` (Body `{"state":…,"questions":{id:{type,instructions,criteria}}}`
   an `<url>/v1/systemone`, für Strands-`serve`, Jev-kompatible Endpunkte und Foundry (?)),
   `OpenRouterDecisionClient` (gleicher Body plus `model`, URL
   `https://openrouter.ai/api/alpha/decisions`, `Authorization: Bearer ${OPENROUTER_API_KEY}`; Format
   vor Umsetzung gegen <https://openrouter.ai/docs/guides/features/decisions> prüfen (?)),
   `LlmEnumDecisionClient` (DeepSeek mit `response_format json_object`, Prompt „answer with
   {"<id>":"<option>"}", Kosten aus TOK-1) und `RuleDecisionClient` (TOK-3-Policy bzw. TOK-5-Parser als
   Orakel).
2. **Config** `decision` in `config/aibrain.json`:
   ```json
   {"decision":{"provider":"systemone","url":"http://127.0.0.1:8765","model":"strands-decider-2b",
     "apiKeyEnv":null,"timeoutMs":800,"minConfidence":0.7,"shuffleOptions":true,
     "price":{"perMillionInput":0.0},"points":{"D1":true,"D2":false,"D3":true,"D4":false}}}
   ```
   Für OpenRouter: `provider:"openrouter"`, `model:"microsoft/microsoft-decision-1"`,
   `apiKeyEnv:"OPENROUTER_API_KEY"`, `perMillionInput:0.042`.
3. **Lokaler Dienst** `scripts/decider_serve.sh` (neu, außerhalb des Server-Prozesses):
   venv anlegen, `pip install strands-decider`, `strands-decider serve <hf-id> --port 8765 --device cpu`
   (bzw. `mps`). Die HF-ID wird **vor** dem Download mit dem Projektinhaber festgelegt
   (Lizenz der Gewichte prüfen, ~4–5 GB). Für Liquid d1: `scripts/d1_serve.py` (FastAPI, 40 Zeilen),
   das `system_one` hinter denselben Pfad `/v1/systemone` legt, damit ein Client reicht.
4. **Entscheidungspunkte** (Fragen werden in `agent/decision/DecisionPoints.java` gebaut):
   - **D1 Skill-Wahl aus Nutzertext:** `state` = Text + Kontextblock (TOK-4); `choice` über
     `gather_wood | mine_resource | obtain_item | follow_player | move_to_player | attack | build_shelter |
     stop | status | other_llm`. Slots (Zahl, Item, Mob) kommen aus TOK-5 (Normalizer/Lexikon). Fehlt ein
     Pflicht-Slot → `other_llm`.
   - **D2 Reflex:** `state` = `Situation` aus TOK-3 als JSON; `choice` über
     `fight | flee | eat | escape_hazard | continue`. Nur im Experiment (Schattenmodus, siehe 5).
   - **D3 Nächster Schritt nach Fehlschlag:** `state` = Skill-Ergebnis-JSON; `choice` über
     `retry_same | expand_radius | obtain_tool_first | drop_filler | ask_player | escalate_llm`.
     Das ersetzt im Erfolgsfall den Reparatur-Call aus TOK-4.
   - **D4 Erfolg plausibel?** `noul` „Erfüllt dieses Ergebnis den Auftrag?" mit Auftrag und
     Verify-Ergebnis. Nur Zweitmeinung, nie Ersatz der RCON-Prüfung.
   - Gegen Reihenfolge-Effekte (2611.09264): Optionen bei jedem Aufruf mischen
     (`shuffleOptions`), keine Option als „empfohlen" markieren, neutrale gleich lange Beschreibungen.
5. **Schattenmodus** (`decision.shadow=true`): Das Decision Model entscheidet parallel, ausgeführt wird
   weiter die Regel bzw. das LLM. Beide Antworten gehen nach `config/aibrain/telemetry/decisions.jsonl`:
   `{"point":"D2","state_hash":"…","options":[…],"dm":{"choice":"flee","confidence":0.81,"ms":142},
   "rule":{"choice":"fight"},"llm":null,"executed":"rule","outcome_ok":true}`. So entstehen echte
   Datensätze ohne Risiko.
6. **Beschriftete Datensätze** `scripts/decision_sets/D1.jsonl … D4.jsonl` (je ≥ 150, D2 ≥ 300):
   D1 aus `intent_corpus.jsonl` (TOK-5), D2 aus Schattenlogs plus synthetischen Lagen (HP 2–20,
   0–5 Mobs, Creeper), D3 aus Fehlschlägen in `usage.jsonl`/Traces. Labels von Hand bzw. Regel-Orakel,
   strittige Fälle mit Notiz. `scripts/decision_eval.py --set D2 --providers rules,llm,strands,openrouter`
   misst Genauigkeit, Brier-Score/ECE, p50/p95-Latenz, USD je 1.000 Entscheidungen, Positions-Bias
   (Genauigkeit bei 3 Reihenfolgen) und schreibt eine Tabelle für `docs/EXPERIMENTS.md`.
7. **Pipeline `decision`** in `TaskRouter` (TOK-4/TOK-8): TOK-5-Normalizer → D1 → bei
   `confidence ≥ minConfidence` und vollständigen Slots Plan aus Vorlage → `PlanExecutor`, sonst
   Pipeline `plan`. D3 vor jedem Reparatur-Call. **Schleifen-Regel nach LoopRoute:** Wiederholt sich
   derselbe Skill-Aufruf zweimal ohne Inventar-Fortschritt, wird das LLM einmal gefragt, danach geht
   die Kontrolle zurück.
8. **Kosten** in `UsageMeter.addDecision` (TOK-1, Feld `decision` in `usage.jsonl`).

## Akzeptanzkriterien
- [ ] AC1 Unit: `SystemOneHttpClientTest` und `OpenRouterDecisionClientTest` gegen einen lokalen
  Mock-Server (Body-Golden-Files, Fehler 429/502 → Fallback), `DecisionPointsTest` (Mischen erhält
  Optionsmenge, IDs stabil).
- [ ] AC2 `decision_eval.py` liefert für D1, D2, D3 eine Tabelle mit mindestens den Verfahren
  `rules`, `llm` (DeepSeek), einem lokalen und einem API-Decision-Model: Genauigkeit, ECE, p50/p95,
  USD/1.000, Positions-Bias.
- [ ] AC3 Einsatz-Schwelle (Entscheidung, nicht Pflicht zu bestehen): Ein Decision Model gilt für
  einen Punkt als **tauglich**, wenn Genauigkeit ≥ LLM − 3 Prozentpunkte **und** ≥ Regeln (bei D2),
  p95 ≤ 500 ms (lokal) bzw. ≤ 800 ms (API), Kosten ≤ 20 % des LLM-Verfahrens, Positions-Bias
  ≤ 3 Prozentpunkte. Das Ergebnis je Punkt steht als „tauglich / nicht tauglich" in
  `docs/EXPERIMENTS.md`.
- [ ] AC4 Bench mit `pipeline=decision` (TOK-8 Variante D), B1–B8 je 5 Läufe: Ergebnis mit
  Erfolgsquote, Tokens (LLM + Decision getrennt) und USD dokumentiert. Ziel (?): Erfolgsquote ≥ Variante
  C (Regeln) und ≥ 50 % weniger LLM-Calls als Variante B.
- [ ] AC5 Schattenmodus D2 läuft ≥ 2 Stunden Labor (beliebige Szenarien), ≥ 300 Einträge in
  `decisions.jsonl`, und Server-Ticks bleiben ≤ 50 ms im Mittel (Decision-Aufrufe asynchron, kein
  Blockieren des Server-Threads).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/decision/*Test.java` (Mock-HTTP über
  `com.sun.net.httpserver.HttpServer`); `scripts/test_decision_eval.py` (Metriken gegen Handwerte).
- **Live:** `scripts/decider_serve.sh` starten, `curl -s localhost:8765/v1/systemone -d @scripts/decision_sets/sample.json`;
  `python3 scripts/decision_eval.py --set D1 --providers rules,llm,strands`; mit Schlüssel zusätzlich
  `openrouter`. Danach `/aibrain pipeline decision` und `bench.py --variant D --reps 5`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Erst Schattenmodus + Offline-Datensätze, dann Variante D im Bench | kein Risiko im Spiel, echte Daten, faire Vergleichbarkeit | Aufwand für Labels | jetzt |
| B Strands Decider lokal (CPU/Mac) | 0 $ pro Aufruf, offline, Apache-2.0-Code | ~4,5 GB RAM, 100–500 ms auf CPU (?), Betrieb eines Python-Dienstes | Entwicklung; später Hosting auf eigener Hardware |
| C Microsoft-Decision-1 über OpenRouter | keine Hardware, 0,042 $/1 M Input, 0 $ Output | Netzlatenz, Datenschutz (nicht EU-In-Region), Beta-Endpunkt `alpha` | wenn lokale Qualität nicht reicht |
| D Liquid d1-3B lokal | sehr schnell auf GPU (8 ms laut Hersteller), multimodal | Lizenzgrenze für kommerziellen Einsatz (?) | Forschung; für das Abo-Produkt Lizenz klären |
| E Kein Decision Model: Regeln (TOK-3/5) + günstiges LLM (AI-1) | eine Technik weniger | lernt nicht aus Daten | wenn AC3 für alle Punkte „nicht tauglich" ergibt |

**Was wäre, wenn …**
- … das Decision Model Unsinn wählt (z. B. `attack` bei „hol holz") → TOK-5 hat das Item-Wort; ein
  Plausibilitätscheck verlangt, dass der gewählte Skill zum extrahierten Slot-Typ passt (Item → kein
  `attack`). Bei Widerspruch gilt `other_llm`. Jeder Widerspruch wird in `decisions.jsonl` als
  `conflict` gezählt.
- … die Confidence oft knapp unter der Schwelle liegt → Schwelle aus der Kalibrierungskurve (ECE)
  ableiten, nicht raten. Ist das Modell schlecht kalibriert, gilt AC3 als nicht erfüllt.
- … der lokale Dienst nicht läuft oder zu langsam ist (Timeout 800 ms) → Fallback auf Regeln (D2)
  bzw. LLM (D1/D3). Gezählt wird `decision_fallback`. Reflexe warten **nie** auf ein Decision Model.
  D2 bleibt Schattenmodus, bis p95 ≤ 100 ms belegt ist.
- … die Kosten trotz Decision Model steigen (viele `other_llm`) → Bericht zeigt den Anteil. Über
  40 % ist D1 nicht wirtschaftlich; dann Regeln ausbauen (TOK-5) statt Modell.
- … ein Anbieter Namen/Preise ändert (die Blogangaben widersprechen sich schon heute) → Preise nur in
  der Config. Jede Messung speichert `provider`, `model` und Datum.

## Risiken und offene Fragen
- Viele Angaben stammen aus Blogs und Herstellerbenchmarks (JevBench, Decision Index). Unabhängige
  Zahlen fehlen. Unsere Datensätze D1–D3 sind die eigentliche Messung.
- Lizenz der Strands-Gewichte und der Liquid-Lizenz `lfm1.0` vor kommerzieller Nutzung prüfen (?).
- Daten an externe Decision-APIs enthalten Chattexte von Spielern (Datenschutz, siehe AI-1 offene Frage).
- Ein zusätzlicher Python-Dienst erschwert den Betrieb auf Mietservern (VISION §4).

**Quellen (abgerufen 2026-12-07):** <https://dev.to/aws/cut-ai-agent-token-costs-with-decision-models-for-tool-selection-2320>,
<https://pinggy.io/blog/best_ai_decision_models/>, <https://www.datacamp.com/blog/top-ai-decision-models>,
<https://strandsagents.com/blog/introducing-strands-decider/>, <https://github.com/strands-labs/strands-decider>,
<https://huggingface.co/LiquidAI/d1-3B>, <https://huggingface.co/perplexity-ai/pplx-decider-v1.2>,
<https://openrouter.ai/microsoft/microsoft-decision-1>, arXiv 2611.25363, 2611.22432, 2611.09264.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
