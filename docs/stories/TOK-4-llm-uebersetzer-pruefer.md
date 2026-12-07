# TOK-4 · LLM als Übersetzer und Prüfer: ein Call erzeugt einen Aktionsplan, Code führt ihn aus

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | TOK-2 (Makro-Skills als Plan-Bausteine), TOK-1 (Phasen-Messung), TOK-3 (Reflexe während der Ausführung). Nutzt AI-1 (welches Modell übersetzt) und AI-3 (Skill-Schrittformat `{"tool","args"}`) |
| **Quelle** | Auftrag des Projektinhabers („das LLM übersetzt nur Nutzertext in Aktionen und prüft das Ergebnis"); AI-1 Alternative E (Planer/Ausführer-Trennung) |
| **Status** | offen |

## User Story
Als Spieler möchte ich einen Auftrag in eigenen Worten geben („hol 10 Holz und bau mir eine
Werkbank"). Ein einziger LLM-Aufruf soll daraus einen Plan machen, den der Bot ohne weitere
LLM-Aufrufe abarbeitet. Das LLM soll nur wieder gefragt werden, wenn etwas schiefgeht oder unklar
ist. Gleiche Bitten sollen gar keinen LLM-Aufruf mehr kosten.

## Ausgangslage (Ist-Zustand)
- `AgentController` ist eine Denk-Handle-Beobachte-Schleife. Jedes Tool-Ergebnis geht ans LLM
  zurück, bis `finish` kommt (`maxSteps` bis 200 im Survival-Setup, AI-1/KNOWN_ISSUES #7). Auch
  triviale Aufgaben brauchen so viele Calls wie Teilschritte (TOK-1-Baseline).
- Das Modell soll heute selbst verifizieren („Verify world changes … before you claim them",
  Systemprompt). Es prüft also mit weiteren teuren Calls (`inventory`, `scan_blocks`).
- Mit TOK-2 gibt es Makro-Skills, die ganze Teilaufgaben deterministisch erledigen und ihr Ergebnis
  am Inventar belegen. Es fehlt eine Ausführung, die mehrere Skills ohne LLM aneinanderreiht.

## Ziel (Soll-Zustand)
- Neue Pipeline `plan` neben der heutigen `loop`: **Übersetzen** (1 LLM-Call, JSON-Plan) →
  **Prüfen des Plans** (deterministisch: Schema, Tool-Whitelist, Item-IDs) → **Ausführen**
  (deterministisch, Skills nacheinander, Reflexe aktiv) → **Ergebnis prüfen** (deterministisch
  über `verify`-Regeln) → **Antwort** (Textvorlage, kein LLM).
- Das LLM wird nur gerufen bei: Mehrdeutigkeit (Rückfrage), fehlgeschlagenem Schritt
  (**Reparatur**, max. 2 Calls) oder Prüfungen, die sich nicht deterministisch ausdrücken lassen
  (`verify:"llm"`).
- Ein Plan-Cache beantwortet gleiche und strukturell ähnliche Anfragen ohne LLM.

## Umsetzung
1. **Aktionsplan-Format** `docs/schemas/action-plan.schema.json` (neu). Die Schritte haben dasselbe
   Format wie AI-3 Skill v2 (`steps[]` mit `tool`/`args`):
   ```json
   {"$schema":"https://json-schema.org/draft/2020-12/schema","title":"aibrain.plan/1","type":"object",
    "required":["schema","intent","steps","verify","reply"],"additionalProperties":false,
    "properties":{
      "schema":{"const":"aibrain.plan/1"},
      "intent":{"enum":["gather","craft","build","fight","follow","move","store","chat","stop","status","other"]},
      "steps":{"type":"array","maxItems":12,"items":{"type":"object","required":["tool","args"],"additionalProperties":false,
        "properties":{"tool":{"type":"string"},"args":{"type":"object"},"note":{"type":"string","maxLength":80}}}},
      "verify":{"type":"array","items":{"type":"object","required":["type"],"properties":{
        "type":{"enum":["inventory_gained","inventory_has","block_at","near_player","entity_killed","llm"]},
        "item":{"type":"string"},"min":{"type":"integer"},"pos":{"type":"array","items":{"type":"integer"}},
        "block":{"type":"string"},"player":{"type":"string"},"radius":{"type":"number"},"entity":{"type":"string"},
        "question":{"type":"string","maxLength":200}}}},
      "reply":{"type":"string","maxLength":160},
      "clarify":{"type":["string","null"],"maxLength":160},
      "confidence":{"type":"number","minimum":0,"maximum":1}}}
   ```
   Beispiel für „hol 10 holz und bau mir eine werkbank":
   ```json
   {"schema":"aibrain.plan/1","intent":"gather",
    "steps":[{"tool":"gather_wood","args":{"count":10}},
             {"tool":"obtain_item","args":{"item":"minecraft:crafting_table","count":1}},
             {"tool":"place_near_player","args":{"item":"minecraft:crafting_table","player":"{speaker}"}}],
    "verify":[{"type":"inventory_gained","item":"#minecraft:logs","min":6},
              {"type":"block_at","block":"minecraft:crafting_table","player":"{speaker}","radius":4}],
    "reply":"Ich hole 10 Holz und stelle dir eine Werkbank hin.","clarify":null,"confidence":0.9}
   ```
   (`verify` ist absichtlich schwächer als der Auftrag: 10 Stämme minus 1 für die Werkbank sind
   6 übrige plus 4 verbaut. Der Übersetzer muss diese Rechnung nicht leisten; siehe Schritt 4.)
2. **Erlaubte Plan-Tools** (`plan/PlanTools.java`, Whitelist): `gather_wood`, `mine_resource`,
   `obtain_item`, `follow_player`, `move_to`, `move_to_player` (neu, dünner Wrapper),
   `place_near_player` (neu: obtain + place im Radius 3 um den Sprecher), `build_box`, `attack`,
   `container`, `drop`, `eat`, `chat`, `stripmine` und `tree_farm` (aus CMP-5, sobald vorhanden).
   Nicht erlaubt: `scan_blocks`, `get_state`, `inventory` und alle Research-/Memory-Tools. Die
   Ausführung beobachtet selbst. Unbekannte Tools führen zu Planfehler → Reparatur.
3. **Übersetzer** `plan/Translator.java`:
   - Ein Call mit `response_format: {"type":"json_object"}`. DeepSeek verlangt dafür das Wort „json"
     und ein Beispiel im Prompt und liefert bei ungültigem JSON leeren `content`
     (<https://api-docs.deepseek.com/guides/json_mode>, abgerufen 2026-12-07). Bei leerem Inhalt
     wird einmal wiederholt.
   - Kurzer Systemprompt (Ziel ≤ 700 Tokens): Rolle, Plan-Schema als kompaktes Beispiel, die
     Plan-Tools mit **einzeiligen** Signaturen (`gather_wood(count) – fells trees until +count logs`),
     Regeln („use obtain_item for anything craftable; never plan scan/inventory; ask via clarify if
     the item or amount is ambiguous"). Keine Tool-Schemas im `tools`-Feld: Das spart den größten
     Block (TOK-7).
   - User-Nachricht: der Nutzertext und ein **Kontextblock** von höchstens 300 Tokens:
     `speaker`, Position gerundet, Biom, Tageszeit, Leben/Hunger, Inventar als
     `item:count`-Liste (Top 20), bekannte Wegpunkte/Basis aus CMP-2 (falls vorhanden).
   - Gezählt wird mit `UsageMeter.Phase.TRANSLATE`. Das Modell wählt AI-1; Default ist die Stufe
     `small` (?), weil Übersetzen leicht ist (in TOK-8 prüfen).
4. **Plan-Prüfer** `plan/PlanValidator.java` (deterministisch, ohne LLM):
   Schema prüfen, Tools auf der Whitelist, Item-/Block-IDs in der Registry (sonst Synonym-Lexikon aus
   TOK-5 versuchen: „holz" → `#minecraft:logs`), Mengen 1–256. `verify` wird **ergänzt**, wenn ein
   Schritt eine eindeutige Nachbedingung hat: `gather_wood(n)` → `inventory_gained #logs ≥ n −
   (für Folgeschritte verbrauchte Menge laut RecipePlanner)`. Ist `clarify != null` oder
   `confidence < 0.5`, wird nicht ausgeführt, sondern die Rückfrage gestellt (Chat).
5. **Ausführer** `plan/PlanExecutor.java implements BotTask`:
   - Führt die Schritte nacheinander als Tasks aus (über `ToolRegistry.get(tool).call(bot, args)`).
     Reflexe (TOK-3) unterbrechen und setzen fort.
   - Nach jedem Schritt: Ist `ok:false`, wird der Schritt genau **einmal deterministisch**
     wiederholt, wenn `stopped ∈ {timeout, unreachable}`, mit größerem Radius bzw. neuem Pfad.
     Sonst → **Reparatur** (Schritt 6).
   - Am Ende wertet `plan/Verifier.java` die `verify`-Regeln über Weltzugriff aus (Inventar-Zuwachs
     gegen Snapshot beim Start, Block im Umkreis, Scoreboard/Kill-Zähler aus BOT-4 oder eigener
     Zähler über `LivingDeathEvent` (?), Abstand zum Spieler).
   - Antwort ohne LLM: `reply` aus dem Plan bei Erfolg. Bei Misserfolg eine Vorlage
     „Hat nicht geklappt: {stopped} ({error})." Gebaut wird mit
     `plan/ReplyTemplates.java` (de/en nach Sprache des Nutzertexts, erkannt von TOK-5).
6. **Reparatur** `plan/Repairer.java` (Phase `REPAIR`): Ein Call mit Originaltext, Plan, Index des
   fehlgeschlagenen Schritts, dessen Ergebnis-JSON (gekürzt auf 400 Zeichen) und dem Kontextblock.
   Erwartet wird ein **Restplan** im selben Schema. Höchstens `plan.maxRepairs` (2) pro Auftrag;
   danach Antwort mit dem Fehler, kein weiterer Versuch. Optional schaltet AI-1 für `REPAIR` auf
   die Stufe `large`.
7. **LLM-Prüfung nur bei Bedarf**: `verify.type == "llm"` (z. B. „sieht die Hütte gut aus?") → ein
   Call (Phase `VERIFY`) mit Frage und deterministischen Messwerten (z. B. Stil-Metriken). Antwort ist
   JSON `{"ok":bool,"reason":"…"}`. Alle anderen Prüfungen laufen ohne LLM.
8. **Plan-Cache** `plan/PlanCache.java`, Datei `config/aibrain/plan_cache.json`:
   - Normalisierung: Kleinschreibung, Umlaute auflösen, Füllwörter entfernen („bitte", „mal",
     „please"), Zahlen → `<n1>`, `<n2>`, Item-Wörter über das TOK-5-Lexikon → `<item1>`, Spielername
     → `<player>`. Beispiel: „hol mal 12 holz" → `hol <n1> <item1>` mit Slots
     `{n1:12, item1:"#minecraft:logs"}`.
   - Eintrag: `{"key":"hol <n1> <item1>","template":{…Plan mit "{n1}","{item1}"…},"lang":"de",
     "hits":17,"ok":16,"fail":1,"last_fail":null,"created":"…","model":"deepseek-flash"}`.
   - Treffer, wenn der Schlüssel exakt passt **oder** die Jaccard-Ähnlichkeit der Token-Mengen
     ≥ 0,85 ist bei gleicher Slot-Anzahl und gleichem Intent-Wort (Verb). Dann werden die Slots
     eingesetzt, und der Plan geht direkt an den Prüfer. Der Treffer kostet **0 LLM-Calls**.
   - Aufgenommen wird nur nach verifiziertem Erfolg (Schritt 5) **und** wenn der Plan keine
     Literale enthält, die nicht aus Slots stammen (z. B. feste Koordinaten). Entfernt wird nach
     2 Fehlschlägen in den letzten 3 Treffern. Höchstens 500 Einträge, LRU.
   - `/aibrain plancache list|clear|explain "<text>"`.
9. **Pipeline-Schalter**: `agent.pipeline` ∈ {`loop`, `plan`, `rules`, `decision`} in
   `config/aibrain.json` (Default bleibt `loop`). `/aibrain pipeline <name>` setzt ihn zur Laufzeit
   (für TOK-8). Ein neuer Einstieg `agent/TaskRouter.java` (`submit(text, source)`) entscheidet:
   bei `plan` → Cache → Translator → Validator → Executor; bei `loop` → `AgentController.submit`.
   Bei `plan` fällt eine Aufgabe mit `intent:"other"` oder einem Plan mit mehr als 12 Schritten
   auf `loop` zurück (Ausweg für komplexe Aufgaben).
10. **Messung**: Phasen `TRANSLATE`, `EXECUTE` (nur Skills, keine LLM-Calls erwartet), `REPAIR`,
    `VERIFY`; Cache-Treffer als `plan_cache:"hit"|"miss"` in `usage.jsonl`.

## Akzeptanzkriterien
- [ ] AC1 Unit: `PlanValidatorTest` (≥ 15 Fälle: unbekanntes Tool, falsche ID, Synonym-Auflösung,
  `clarify` stoppt, Mengen außerhalb 1–256, ergänzte `verify`-Regeln), `PlanCacheTest` (Normalisierung
  de/en, Slot-Einsetzen, Jaccard-Schwelle, Entfernen nach 2/3 Fehlschlägen), `TranslatorParseTest`
  (leerer Content → Retry, kaputtes JSON → Fehler).
- [ ] AC2 Bench (TOK-1) mit `pipeline=plan`, Aufgaben B1, B2, B3, B5, B6, B8, je 5 Läufe, Sprache
  gemischt: Erfolgsquote ≥ Baseline A − 5 Prozentpunkte **und** Median-Tokens je Aufgabe ≥ 80 %
  niedriger als Baseline A.
- [ ] AC3 In allen gültigen Läufen aus AC2 gilt `by_phase.EXECUTE.calls == 0` und
  `llm.calls ≤ 3` (1 Übersetzung + höchstens 2 Reparaturen). Median `llm.calls == 1`.
- [ ] AC4 Plan-Cache: Ein zweiter Lauf mit derselben Formulierung und ein Lauf mit anderer Zahl
  („hol 12 holz" nach „hol 10 holz") kosten je **0 LLM-Calls**, bei gleicher Erfolgsprüfung.
- [ ] AC5 Mehrdeutigkeit: „hol mir was zum Bauen" führt zu einer Chat-Rückfrage (`clarify`) und
  **keiner** Weltänderung (Inventar und Position unverändert, ±1 Block).
- [ ] AC6 Reparatur: B5 `sand-8` mit absichtlich entferntem Sandfeld (Setup ohne `fill`) und Sand erst
  in 70 Blöcken Entfernung → `stopped:"no_source"` → genau 1 Reparatur-Call (z. B. Radius 96).
  Ergebnis ist entweder Erfolg oder eine ehrliche Fehlermeldung. Nie `ok` ohne NBT-Zuwachs.
- [ ] AC7 Kein Rückschritt: Labor-Szenario `shelter-night` mit `pipeline=plan` besteht mindestens
  so oft wie mit `loop` (3 Läufe je Variante) oder fällt nachweisbar auf `loop` zurück (Logzeile
  `TaskRouter fallback loop reason=…`).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/plan/PlanValidatorTest.java`, `PlanCacheTest.java`,
  `TranslatorParseTest.java`, `VerifierTest.java` (Inventar-Snapshots, Tag-Zählung).
- **Live:** `/aibrain pipeline plan`, dann `python3 scripts/bench.py --task B1-wood-10,B3-wooden-pickaxe,B6-torches-8 --variant B --reps 5`.
  Cache-Test: zwei Läufe `--prompt "hol 10 holz"` und `--prompt "hol 12 holz"`, danach
  `python3 scripts/rcon.py "aibrain plancache list"`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Plan-dann-Ausführen mit JSON-Plan, deterministischer Prüfung und Reparatur bei Fehler | 1 Call für die meisten Aufgaben, testbar, Cache möglich | Plan veraltet bei großen Weltänderungen; braucht starke Skills (TOK-2) | Standard für einfache und mittlere Aufgaben |
| B Heutige Schleife, aber nur mit Makro-Tools (A') | kaum Umbau | weiter 1 Call pro Skill plus Prüf-Calls | Zwischenschritt, Messpunkt in TOK-8 |
| C Function-Calling statt JSON-Plan (Modell ruft `submit_plan(steps)`) | Schema-Prüfung durch den Anbieter | Tool-Schemas wieder im Prompt; striktes Schema bei DeepSeek ungeklärt (?) | wenn JSON-Mode zu oft leeren Content liefert |
| D LLM schreibt Code (Voyager-Stil, JS/Java-Skript) | maximal flexibel | Sicherheitsrisiko, Sandbox nötig, schwer prüfbar | nicht im Companion-Betrieb |
| E Regel-Parser ohne LLM (TOK-5) | 0 Tokens | nur bekannte Formulierungen | vorgeschaltet; A ist der Fallback |

**Was wäre, wenn …**
- … ein Zombie während der Plan-Ausführung angreift → TOK-3 regelt es, der Plan läuft weiter. Kein
  LLM-Call. Im Ergebnis steht `interrupts`.
- … das LLM einen Unsinnsplan liefert (z. B. `mine_resource diamond_ore` bei „hol Holz") → Prüfer
  besteht (Schema ok), aber `verify` aus dem Auftrag fehlt nicht: TOK-5 erkennt das Item-Wort
  „holz" im Text. Passt kein Planschritt dazu, gibt es einen Planfehler `intent_mismatch` und einen
  zweiten Übersetzungs-Call mit Hinweis. Nach dem zweiten Fehlschlag gibt es eine Rückfrage.
- … kein Baum im Umkreis steht → `gather_wood` meldet `no_source`; ein Reparatur-Call schlägt
  `radius:96` oder eine Rückfrage vor („Hier gibt es keine Bäume. Soll ich weiter suchen?").
- … das Inventar voll ist → Skill meldet `inventory_full`. Reparatur-Plan:
  `drop` von Füllmaterial oder `container` in eine bekannte Truhe (CMP-2-Gedächtnis), dann Rest.
- … der Cache einen falschen Plan wiederverwendet (gleicher Wortlaut, andere Bedeutung, z. B.
  Spielername als Item) → die Prüfung schlägt fehl, `fail` zählt. Nach 2 von 3 Fehlschlägen wird
  der Eintrag gelöscht. Pläne mit `player`-Slot werden nur bei identischem Sprecher-Kontext genutzt.
- … die Kosten trotz Plan steigen (viele Reparaturen) → `usage.jsonl` zeigt `REPAIR`-Anteil. Liegt
  er über 30 % der Calls, meldet `bench.py --report` eine Warnung. Ursache sind dann meist schwache
  Skills: in TOK-2 nachbessern, nicht im Prompt.

## Risiken und offene Fragen
- „Prüft das Ergebnis" (Wunsch des Projektinhabers) setzen wir standardmäßig **deterministisch** um.
  Das LLM prüft nur `verify:"llm"`. Das folgt der Projektregel „Erfolg nur aus dem Weltzustand"
  (LEARNINGS). Ob der Inhaber zusätzlich eine LLM-Zusammenfassung will, ist offen (?).
- Zähler für getötete Entities ohne Scoreboard im Mod (Ereignis-Hook) muss gebaut werden (?).
- `place_near_player`/`move_to_player` sind neue kleine Tools. Wenn eine C1-Modi-Story sie liefert,
  wird sie genutzt.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
