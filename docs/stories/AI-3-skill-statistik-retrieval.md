# AI-3 · Skill-Statistik und Retrieval: Erfolgsquote je Skill, nur passende Skills in den Prompt

| Feld | Wert |
|---|---|
| **Epic** | AI — KI und Lernen |
| **Priorität** | P1 (Grundlage für AI-4, AI-5, AI-7; TODO führt es als P2) |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – ; nutzt TOK-1 (Token-Zählung) für die Token-ACs und hält das Budget aus TOK-7 (Kontext-Diät) ein. Skill-Format v2 muss mit TOK-2 (deterministische Makro-Skills) abgestimmt sein |
| **Quelle** | TODO P2 „Skill-Statistik" und „Retrieval"; VISION §5 „Selbstverbesserung"; `docs/examples/skill-torch-light.json` |
| **Status** | offen |

## User Story
Als Entwickler möchte ich, dass jeder gespeicherte Skill zählt, wie oft er angeboten, benutzt und
unabhängig bestätigt wurde, und dass nur passende Skills mit belegter Erfolgsquote in einem festen
Token-Budget in den Prompt kommen, damit die Skill-Bibliothek wachsen kann, ohne Kosten und
Fehlleitungen mitwachsen zu lassen.

## Ausgangslage (Ist-Zustand)
- `memory/SkillStore.java`:
  - `save(...)` schreibt bei jedem Aufruf `success = 1|0` und `failures = 0|1` **neu**; es gibt keine
    Zählung über mehrere Läufe. Ein zweites `save_skill` mit gleichem Namen überschreibt alles.
  - `promptBlock(task)` → `search(task, 3)`: Treffer, wenn irgendein Task-Token mit mehr als 2 Zeichen
    in Name/`when_to_use`/`steps` vorkommt. Füllwörter wie „the", „and", „with" zählen mit. Der
    Erfolgsbonus `min(2, success*0.1)` ist bei `success ∈ {0,1}` wirkungslos.
  - Kein Token-Budget: `steps` werden vollständig angehängt.
- `agent/tools/MemoryTools.java`: Das Schema von `save_skill` deklariert `steps` als **string**
  („as a JSON array of strings"). Folge: `docker/mc-data/config/aibrain/skills/survive_and_hunt_hostiles.json`
  und `docs/examples/skill-torch-light.json` speichern `steps` als Array mit **einem** String, der
  selbst ein JSON-Array ist.
- Erfolg wird nur selbst gemeldet (`success` im `save_skill`-Aufruf). Projektregel
  (`docs/HANDOVER.md` §6): „Eine Agenten-Antwort ist kein Beweis." Die Laborprüfungen
  (`scripts/lab.py`, `state/runs.jsonl`) fließen nicht zurück.
- Es gibt keinen strukturierten Verlauf eines Laufs. Das Serverlog enthält `Tool <name> <args> ->
  immediate|task` und `Task finished: … -> OK|FAIL …` (Beleg: `docker/mc-data/logs/latest.log`),
  aber ohne Task-Id und ohne Zuordnung zu Skills.

## Ziel (Soll-Zustand)
- Skill-Format v2 mit strukturierten Schritten, Vorbedingungen, Status und Statistik; alte Dateien
  werden beim Laden migriert.
- Jeder Agentenlauf hat eine `task_id` und eine Trace-Datei (JSONL). Sie ist die gemeinsame
  Datengrundlage für AI-4 (Reflexion) und AI-5 (Trace→Skill).
- Statistik: `injected`, selbst gemeldete Erfolge/Fehlschläge, **vom Labor bestätigte**
  Erfolge/Fehlschläge.
- Retrieval: BM25-ähnliche Relevanz ohne Stoppwörter, Mindestrelevanz, Erfolgsgewichtung,
  Ausschluss von Kandidaten und stillgelegten Skills, hartes Token-Budget.

## Umsetzung
1. **Skill-Format v2** (`config/aibrain/skills/<id>.json`; Kandidaten unter
   `config/aibrain/skills/candidates/<id>.json`, siehe AI-4/AI-5). JSON-Schema:
   ```json
   {
     "$schema": "https://json-schema.org/draft/2020-12/schema",
     "title": "AIBrain skill v2",
     "type": "object",
     "required": ["schema", "id", "name", "when_to_use", "steps", "status", "stats"],
     "properties": {
       "schema": {"const": 2},
       "id": {"type": "string", "pattern": "^[a-z0-9_-]{3,64}$"},
       "name": {"type": "string"},
       "when_to_use": {"type": "string", "maxLength": 300},
       "keywords": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
       "preconditions": {
         "type": "object",
         "properties": {
           "inventory_all": {"type": "array", "items": {"$ref": "#/$defs/stack"}},
           "inventory_any": {"type": "array", "items": {"$ref": "#/$defs/stack"}},
           "dimension": {"type": "string"},
           "mods": {"type": "array", "items": {"type": "string"}}
         },
         "additionalProperties": false
       },
       "steps": {
         "type": "array", "minItems": 1, "maxItems": 20,
         "items": {
           "type": "object",
           "required": ["tool"],
           "properties": {
             "tool": {"type": "string"},
             "args": {"type": "object"},
             "note": {"type": "string", "maxLength": 200}
           }
         }
       },
       "notes": {"type": "string", "maxLength": 600},
       "source": {"enum": ["agent", "trace", "reflection", "playbook", "manual", "migrated"]},
       "status": {"enum": ["candidate", "active", "retired"]},
       "stats": {
         "type": "object",
         "required": ["injected", "self_success", "self_fail", "verified_pass", "verified_fail"],
         "properties": {
           "injected": {"type": "integer"}, "used": {"type": "integer"},
           "self_success": {"type": "integer"}, "self_fail": {"type": "integer"},
           "verified_pass": {"type": "integer"}, "verified_fail": {"type": "integer"},
           "last_used": {"type": ["string", "null"]}, "last_verified": {"type": ["string", "null"]}
         }
       },
       "provenance": {
         "type": "object",
         "properties": {"task_ids": {"type": "array", "items": {"type": "string"}}, "created": {"type": "string"}}
       },
       "updated": {"type": "string", "format": "date-time"}
     },
     "$defs": {"stack": {"type": "object", "required": ["item", "count"],
       "properties": {"item": {"type": "string"}, "count": {"type": "integer", "minimum": 1}}}}
   }
   ```
   Ob TOK-2 (Makro-Skills) ein ausführbares Format mit Parametern definiert: `steps[].args` ist
   absichtlich ein freies Objekt, damit ein TOK-2-Makro denselben Schritt-Typ nutzen kann.
   Vor Umsetzung mit TOK-2 abgleichen, kein zweites Format erfinden.
2. **Migration** in `SkillStore.load(Path)`: v1 erkannt an fehlendem `schema`.
   - `steps`: Ist ein Element ein String, der mit `[` beginnt, wird er als JSON-Array geparst; jeder
     String-Schritt wird zu `{"tool": <erstes Wort, wenn es ein registrierter Tool-Name ist, sonst "note">,
     "note": <Text>}`.
   - `success`/`failures` → `stats.self_success`/`stats.self_fail`; `status: "active"`,
     `source: "migrated"`; `updated` von Millisekunden nach ISO-8601.
   - Die Datei wird erst beim nächsten Schreiben im v2-Format gespeichert (Original bleibt bis dahin
     unverändert; Sicherung `<id>.v1.json`).
3. **`save_skill` korrigieren** (`MemoryTools.saveSkillTool`): `steps` als
   `{"type":"array","items":{"type":"object","properties":{"tool":{"type":"string"},"args":{"type":"object"},"note":{"type":"string"}},"required":["tool"]}}`.
   Ein String wird weiter akzeptiert und wie in Schritt 2 umgewandelt. Speichern mit bestehendem
   Namen **merged**: `steps`/`notes` werden ersetzt, `stats` bleiben und `provenance.task_ids` wächst.
   Ein neuer Skill vom Agenten startet als `status: "active"` (wie heute), aber mit
   `stats` = 0 außer `self_success`.
4. **Trace** (`agent/AgentTrace.java`, neu): eine Datei pro Lauf
   `config/aibrain/traces/<task_id>.jsonl`, `task_id` aus TOK-1 (`yyyyMMdd-HHmmss-<4 hex>`, erzeugt in
   `AgentController.submit()`). Token und Kosten stehen nicht im Trace, sondern in TOK-1s
   `usage.jsonl` (gleiche `task_id`); das `llm`-Ereignis unten ist nur ein Verweis pro Schritt.
   Ereignisse (je eine JSON-Zeile):
   ```json
   {"t":"start","task_id":"…","ts":"…","task":"…","pos":[1.5,64,2.5],"dimension":"minecraft:overworld",
    "inventory":{"minecraft:stick":8},"skills_injected":["craft_torches"],"playbooks_injected":[],"lessons_injected":[]}
   {"t":"llm","step":3,"tier":"small","usage":{"prompt":5120,"completion":90}}
   {"t":"tool","step":3,"call_id":"call_1","name":"craft","args":{"item":"minecraft:torch","count":4},
    "ok":true,"error":null,"result":"<= 400 Zeichen","ms":120}
   {"t":"event","step":7,"kind":"death","detail":"Spider killed AIBrain"}
   {"t":"end","outcome":"OK|FAIL","reason":"…","summary":"…","skills_used":["craft_torches"],
    "inventory":{"minecraft:torch":2},"pos":[…],"steps":12}
   {"t":"verdict","source":"lab","scenario":"torch-light","passed":true,"infra":null,"checks":[{"name":"torch","ok":true}]}
   ```
   - Aufrufstellen in `AgentController`: `submit()` → `start`; nach jedem Tool-Ergebnis in
     `appendToolResult(callId, content)` → `tool` (`ok` aus dem JSON gelesen, fehlt es → `null`);
     `finishAgent`/`fail` → `end`; Tod → `event`. `llm` nur, wenn TOK-1 `usage` liefert (Tier aus AI-1, falls aktiv).
   - Aufbewahrung: `learning.traces.keepDays` (Default 14), älteste beim Start löschen.
5. **`finish` erweitern** (`CoreTools`, Tool `finish`): optionales Feld
   `skills_used: string[]` („ids of LEARNED SKILLS you followed"). Zusätzlich heuristisch:
   Ein injizierter Skill gilt als benutzt, wenn mindestens 60 % seiner `steps[].tool`-Namen in
   gleicher Reihenfolge (als Teilfolge) in den erfolgreichen Tool-Aufrufen des Laufs vorkommen.
   `skills_used` im `end`-Ereignis = Vereinigung beider.
6. **Statistik** (`memory/SkillStats.java`):
   - Bei `start`: `injected++` je injiziertem Skill.
   - Bei `end`: je benutztem Skill `used++`, dann `self_success++` (Outcome OK) bzw. `self_fail++`.
   - Bei `verdict` (Schritt 7) mit `infra == null`: je benutztem Skill `verified_pass++` bzw.
     `verified_fail++`. INFRA-Läufe ändern nichts.
   - Effektive Erfolgsrate (Beta-Prior 1/1, Selbstmeldungen halb gewichtet):
     `p = (verified_pass + 0.5*self_success + 1) / (verified_pass + verified_fail + 0.5*(self_success+self_fail) + 2)`.
   - Automatisch `retired`, wenn `verified_pass + verified_fail >= 3` und
     `verified_pass / (verified_pass + verified_fail) < 0.34`. Rückkehr nur manuell
     (`/aibrain skills activate <id>`) oder durch Überschreiben mit `save_skill`.
   - Schreiben atomar (temporäre Datei + `Files.move(ATOMIC_MOVE)`), weil Lab und Agent fast
     gleichzeitig schreiben können.
7. **Laborurteil zurückmelden**: neuer RCON-Befehl `/aibrain learn verdict <pass|fail|infra>
   <scenario> [checks-json]` in `command/BotCommands.java`; bezieht sich auf die `task_id` des
   zuletzt beendeten Laufs, hängt das `verdict`-Ereignis an dessen Trace und aktualisiert die
   Statistik. `scripts/lab.py` → `run_scenario()` ruft ihn nach den Prüfungen auf (auch für
   `infra`) und speichert die `task_id` (aus `aibrain agent` oder `aibrain learn last`) im Datensatz
   in `state/runs.jsonl` als `"task_id"`.
8. **Retrieval** (`memory/SkillRetriever.java`, ersetzt `SkillStore.search/promptBlock`):
   - Tokenisierung: Kleinbuchstaben, Split an `[^a-z0-9_:]`, Ids `minecraft:torch` zusätzlich als
     `torch`; englische + deutsche Stoppwortliste (Datei `src/main/resources/aibrain/stopwords.txt`);
     einfache Stammform (`torches → torch`, `-ing`, `-ed`, `-s`).
   - Felder: `name`, `keywords` (Gewicht 3), `when_to_use` (2), `steps[].tool`/`args`-Ids (1).
   - Relevanz: BM25 (`k1=1.2`, `b=0.75`) über die aktiven Skills.
   - Score: `relevance * (0.5 + p)`; nur `status == active`; Mindestrelevanz `minRelevance`
     (Default 1.5 (?)) und mindestens 2 verschiedene getroffene Terme, sonst kein Treffer.
   - Vorbedingungen: Wenn `preconditions.mods` nicht installiert sind oder `dimension` nicht passt
     → ausfiltern. `inventory_*` wird nicht gefiltert, sondern im Block als „needs: …" angezeigt.
   - Budget: höchstens `maxInPrompt` (Default 3) Skills und `maxPromptTokens` (Default 450)
     geschätzte Token (`ceil(chars/3.5)`, Kalibrierung über TOK-1). Schritte werden ab dem 8. mit
     „… (+n steps, call recall_skills <id>)" gekürzt.
   - Blockformat:
     ```
     LEARNED SKILLS (verified rate in brackets; follow only if the situation matches):
     - craft_torches [3/3 verified]: When you hold coal and sticks. needs: coal x1, stick x1.
       steps: craft(item=minecraft:torch,count=4) -> place_block(item=minecraft:torch)
     ```
9. **PromptBuilder** (`agent/PromptBuilder.java`, neu): baut den Systemprompt einmal pro Aufgabe
   aus Basisprompt + Blöcken in fester Reihenfolge MODS (AI-2) → PLAYBOOKS (AI-7) → SKILLS (diese
   Story) → LESSONS (AI-4). Jeder Block hat ein eigenes Budget; das Gesamtbudget und das Kürzen des
   Verlaufs regelt TOK-7. `AgentController.submit()` ruft nur noch `PromptBuilder.build(task, ctx)`.
10. **Config** `learning.skills`: `{"maxInPrompt":3,"maxPromptTokens":450,"minRelevance":1.5,
    "retireBelow":0.34,"retireMinEvidence":3}`; `learning.traces.keepDays: 14`.
11. **Befehle**: `/aibrain skills` (Tabelle: id, status, injected, used, verified x/y, p),
    `/aibrain skills retire|activate <id>`, `/aibrain skills explain "<task>"` (welche Skills mit
    welchem Score gewählt würden; für Tests ohne LLM).

## Akzeptanzkriterien
- [ ] AC1 Migration: `SkillMigrationTest` lädt `docs/examples/skill-torch-light.json` und
  `survive_and_hunt_hostiles.json` (als Test-Ressourcen kopiert) → v2 mit 7 bzw. 9 Schritten,
  `stats.self_success == 1`, Schema-Validierung grün.
- [ ] AC2 Retrieval offline (`SkillRetrieverTest`, Fixture-Bibliothek mit 30 Skills):
  „craft 4 torches and place them" → `craft_torches` auf Platz 1; „build a 3x3 dirt shelter" →
  kein Fackel-Skill; „the and with for" → leere Liste; ein `retired`- und ein `candidate`-Skill mit
  perfektem Textmatch erscheinen nie.
- [ ] AC3 Budget unabhängig von der Bibliotheksgröße: `/aibrain skills explain` bzw. Unit-Test
  zeigt für jede der 20 Lab-/Survival-Aufgabentexte einen Block ≤ 450 geschätzte Token. Live
  (mit TOK-1): `prompt_tokens` der **ersten** Anfrage von `torch-light` unterscheidet sich bei
  10 vs. 100 Skills in der Bibliothek um ≤ 60 Token (?).
- [ ] AC4 Statistik aus dem Labor: Zwei Läufe `python3 scripts/lab.py --id torch-light` →
  `config/aibrain/skills/<torch-skill>.json` hat `injected` +2 und `verified_pass + verified_fail`
  +k, wobei k = Zahl der Läufe, in denen der Skill im `end`-Ereignis unter `skills_used` steht;
  jedes `verdict` stimmt mit `passed` des zugehörigen Datensatzes in `state/runs.jsonl`
  (gleiche `task_id`) überein.
- [ ] AC5 INFRA zählt nicht: Ein Lauf mit gelöschtem API-Key (bzw. `aibrain remove` mitten im
  Lauf) ändert keine `verified_*`-Werte (Datei-Diff leer bis auf `injected`).
- [ ] AC6 Auto-Retire: Ein Skill mit 0/3 bestätigten Läufen hat `status: retired` und fehlt im
  `start`-Ereignis des nächsten Traces unter `skills_injected`.
- [ ] AC7 Trace vollständig: Für einen Lauf stimmt die Zahl der `tool`-Ereignisse mit der Zahl der
  `Tool `-Zeilen im Serverlog überein (Skript `scripts/trace_check.py <task_id>`).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/memory/SkillMigrationTest.java`,
  `SkillRetrieverTest.java`, `SkillStatsTest.java` (Formel, Retire, INFRA), `AgentTraceTest.java`
  (Ereignisse serialisiert, atomar geschrieben), `PromptBuilderTest.java` (Reihenfolge, Budgets,
  Block unverändert über mehrere Requests → Cache-freundlich).
- **Unit Python:** `scripts/test_lab_verdict.py` (Befehl wird mit richtigen Werten gebaut,
  `task_id` landet im Datensatz).
- **Live:** `lab.py --id torch-light` zweimal, dann
  `python3 scripts/rcon.py "aibrain skills"`, `cat …/skills/*.json`,
  `python3 scripts/trace_check.py <task_id>`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A BM25 + Stoppwörter + Erfolgsgewicht + Budget (empfohlen) | ohne externen Dienst, deterministisch, testbar, schnell | Synonyme („log" vs. „wood") nur über `keywords` | jetzt; bis einige hundert Skills |
| B Embeddings (wie Voyager: Beschreibung einbetten, Top-k) | findet Synonyme | DeepSeek bietet laut Doku keinen Embedding-Endpunkt (?); zusätzlicher Anbieter/Modell, Kosten, nicht deterministisch | ab ~300 Skills oder wenn AC2-artige Fehlgriffe zunehmen; Endpunkt dann konfigurierbar |
| C LLM wählt Skills (Liste der Namen an kleines Modell) | versteht die Aufgabe | zusätzlicher Aufruf pro Aufgabe, Kosten, schwer testbar | nur als Reranker für die Top-10 aus A |
| D Alle Skills in den Prompt (heute faktisch Top-3 ohne Schwelle) | einfach | Kosten wachsen mit der Bibliothek; falsche Skills lenken ab | nie |
| E Nur Selbstmeldung als Erfolgssignal | kein Lab-Umbau | widerspricht Projektregel „Agentenantwort ist kein Beweis" | nie allein |

**Was wäre, wenn …**
- … ein Skill nur im Survival-Lauf (`scripts/survival_test.py`) und nicht im Labor genutzt wird →
  `survival_test.py` ruft denselben `learn verdict`-Befehl (Szenario `survival-full`); sonst
  bleibt es bei Selbstmeldungen mit halbem Gewicht.
- … zwei Skills fast gleich sind (gleiche Tool-Folge) → beide werden gefunden; Dubletten
  zusammenführen ist Aufgabe von AI-5 (Signatur-Abgleich). Bis dahin: bei gleichem Score nur den mit
  mehr `verified_pass` anzeigen.
- … ein Skill in einer Welt gut und in einer anderen schlecht ist (Weltzustand, KNOWN_ISSUES #10)
  → Auto-Retire erst ab 3 bestätigten Läufen; `/aibrain skills activate` hebt auf. Langfristig
  Vorbedingungen schärfen (AI-5).
- … der Agent `skills_used` erfindet (Id existiert nicht) → unbekannte Ids werden verworfen und im
  Trace als `unknown_skill_ids` vermerkt.
- … Lab und Agent gleichzeitig dieselbe Skill-Datei schreiben → atomarer Move; das Lab schreibt
  nur über RCON (Serverthread), also seriell mit dem Agenten.

## Risiken und offene Fragen
- Stoppwortlisten und `minRelevance` sind Startwerte (?), nach 2 Wochen Laborbetrieb anhand von
  `/aibrain skills explain` nachjustieren.
- Trace-Dateien können Chat-Inhalte von Spielern enthalten (Companion-Betrieb): Aufbewahrung
  begrenzt (14 Tage); Datenschutz vor Hosting (H3) klären.
- Überschneidung mit TOK-7: Wenn TOK-7 ein globales Prompt-Budget einführt, liefert diese Story nur
  den SKILLS-Block mit eigenem Teilbudget; die Summe regelt TOK-7.

**Quellen:** Voyager, Wang et al. 2023, arXiv:2305.16291 (Skill-Bibliothek, Retrieval über
Beschreibungen); Robertson & Zaragoza 2009, „The Probabilistic Relevance Framework: BM25 and Beyond".

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
TODO P2 „Skill-Statistik" und „Retrieval" abhaken.
