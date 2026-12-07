# TOK-5 · Regelbasierter Intent-Parser für häufige Befehle (de/en) mit LLM-Fallback

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | TOK-2 (Skills als Ziele), TOK-4 (Aktionsplan-Format, `TaskRouter`, Plan-Cache nutzt das Lexikon), TOK-1 (Korpus aus `bench_tasks.json`, Messung) |
| **Quelle** | Auftrag des Projektinhabers (einfache Befehle ohne LLM); VISION §3 (Steuerung über Spiel-Chat) |
| **Status** | offen |

## User Story
Als Spieler möchte ich häufige Befehle wie „hol 10 holz", „folge mir" oder „bau eine hütte" sofort
ausgeführt sehen, ohne dass ein Sprachmodell gefragt wird. Nur was der Bot nicht sicher versteht,
geht an das LLM.

## Ausgangslage (Ist-Zustand)
- Jeder Text aus `/aibrain task` geht ungefiltert an `AgentController.submit` (`command/BotCommands.java`).
  Auch „stop" oder „status" würden heute ein LLM starten. Für `stop` gibt es nur den Befehl
  `/aibrain stop`.
- Ein Chat-Eingang (Spieler schreibt „Max, hol Holz") existiert noch nicht. In `src/main` gibt es keinen
  `ServerMessageEvents`-Hook. Er ist VISION §3 „als Nächstes" und wird hier nur als Einstiegspunkt
  vorgesehen.
- Mit TOK-4 entsteht ein Aktionsplan-Format. Ein Plan aus Regeln ist dasselbe JSON wie ein Plan aus
  dem LLM.

## Ziel (Soll-Zustand)
- `agent/intent/IntentParser` erkennt deterministisch rund 15 Absichten in Deutsch und Englisch,
  extrahiert Menge, Item, Spieler und Richtung und liefert einen `aibrain.plan/1`-Plan (TOK-4) mit
  `confidence`.
- Bei Treffer mit hoher Sicherheit: Ausführung ohne LLM (Pipeline `rules`). Sonst Fallback auf
  Plan-Cache → Übersetzer (TOK-4) → Loop.
- Gemessen an einem Korpus: Präzision und Abdeckung.

## Umsetzung
1. **Dateien** (Paket `gg.kai.aibrain.agent.intent`, keine Minecraft-Klassen außer im Lexikon-Loader):
   `IntentParser.java`, `Normalizer.java`, `Lexicon.java`, `IntentRule.java`, `ParseResult.java`;
   Ressourcen `src/main/resources/aibrain/intent/lexicon.de.json`, `lexicon.en.json`, `rules.json`.
   Eigene Einträge in `config/aibrain/intent/*.json` überschreiben die mitgelieferten.
2. **Normalizer**: Kleinschreibung, `ä→ae` usw. nur für den Abgleich (Original bleibt), Satzzeichen weg,
   Anrede entfernen (Bot-Name, „hey", „bitte", „mal", „please", „can you"), Zahlwörter → Ziffern
   (`zehn`, `ein dutzend`=12, `a stack`/`ein stack`=64, `halben stack`=32), Sprache bestimmen über
   Stoppwort-Zählung (`de`/`en`).
3. **Lexikon** (Synonyme → IDs/Tags), Beispiel `lexicon.de.json`:
   ```json
   {"items":{"holz|stamm|staemme|baumstamm":"#minecraft:logs","bretter|planken":"#minecraft:planks",
     "stein|bruchstein|cobble":"minecraft:cobblestone","sand":"minecraft:sand","kohle":"minecraft:coal",
     "fackel|fackeln":"minecraft:torch","werkbank":"minecraft:crafting_table",
     "holzspitzhacke|holzpicke":"minecraft:wooden_pickaxe","steinspitzhacke|steinpicke":"minecraft:stone_pickaxe",
     "eisen":"minecraft:iron_ingot","essen|nahrung":"#aibrain:food"},
    "mobs":{"zombie|zombies":"minecraft:zombie","skelett|skelette":"minecraft:skeleton","spinne|spinnen":"minecraft:spider"}}
   ```
   Fehlt ein Wort, wird die Item-Registry nach Pfadnamen durchsucht (`oak_log` ↔ „oak log"), nur für
   `en`. Flexionsformen werden über eine kleine Endungsliste abgeschnitten (`-en`, `-e`, `-s`).
4. **Regeln** `rules.json`: geordnete Liste. Die erste passende Regel mit allen Pflicht-Slots gewinnt.
   Muster sind Regex auf dem normalisierten Text mit benannten Gruppen:
   ```json
   [{"intent":"stop","pattern":"^(stop|stopp|halt|hoer auf|abbrechen|cancel)$","plan":{"tool":"__stop"},"confidence":0.99},
    {"intent":"status","pattern":"^(status|was machst du|what are you doing)$","plan":{"tool":"__status"},"confidence":0.95},
    {"intent":"gather","pattern":"^(hol|sammel|besorg|bring|fäll|faell|get|collect|gather|chop)( mir| me)? (?<n>\\d+)? ?(?<item>[a-z_ ]+)$",
     "slots":{"n":{"default":1,"max":256},"item":{"lex":"items","required":true}},
     "plan":{"choose":{"#minecraft:logs":"gather_wood","raw":"mine_resource","craftable":"obtain_item"}},"confidence":0.9},
    {"intent":"craft","pattern":"^(mach|bau|craft|crafte|herstellen|make|build) (mir |me )?(?<n>\\d+ )?(eine?n? |an? )?(?<item>[a-z_ ]+)$",
     "slots":{"item":{"lex":"items","required":true,"must_be":"craftable"}},"plan":{"tool":"obtain_item"},"confidence":0.85},
    {"intent":"follow","pattern":"^(folg|folge|komm mit|follow)( mir| me)?$","plan":{"tool":"follow_player","args":{"name":"{speaker}"}},"confidence":0.95},
    {"intent":"come","pattern":"^(komm|komm her|come|come here)$","plan":{"tool":"move_to_player","args":{"name":"{speaker}"}},"confidence":0.95},
    {"intent":"fight","pattern":"^(toete|töte|kill|attack|greif) (den |die |das |the )?(?<mob>[a-z ]+)$",
     "slots":{"mob":{"lex":"mobs","required":true}},"plan":{"tool":"attack","args":{"type":"{mob}","count":1}},"confidence":0.9},
    {"intent":"build","pattern":"^(bau|build) (eine?n? |a )?(huette|hütte|haus|unterschlupf|shelter|hut)$",
     "plan":{"macro":"shelter_3x3"},"confidence":0.8}]
   ```
   `plan.choose` wählt den Skill über das Item: Tag `#logs` → `gather_wood`, Block-Drop ohne Rezept →
   `mine_resource`, sonst `obtain_item` (Entscheidung über `RecipeIndex`/`SourceCatalog` aus TOK-2).
   `macro:"shelter_3x3"` ist eine feste Planvorlage in `rules.json`: `obtain_item dirt 40` →
   `build_box` hollow 5×4×5 mit Tür um die Bot-Position, dazu `verify` wie Labor `check_shelter`.
5. **ParseResult**: `record ParseResult(String intent, JsonObject plan, double confidence, String lang,
   Map<String,String> slots, String ruleId, List<String> unknownWords)`. Die Confidence sinkt um 0,2
   je unbekanntem Inhaltswort, das kein Füllwort ist (z. B. „hol 10 holz **vom hügel dort**" → 0,5).
6. **Einbindung** in `TaskRouter` (TOK-4): Pipeline `rules` = Parser → bei `confidence ≥
   intent.minConfidence` (0,8) Plan an `PlanValidator`/`PlanExecutor` → sonst Pipeline `plan`.
   `__stop`/`__status` werden direkt bedient (`TaskManager.clear()`, Statuszeile), auch in der
   Pipeline `loop`. Dafür ist nie ein LLM nötig. Ein Chat-Eingang (wenn gebaut) ruft denselben
   `TaskRouter` mit `source:"chat"` und `speaker`.
7. **Korpus und Messung** `scripts/intent_corpus.jsonl` (neu, ≥ 200 Zeilen, de/en gemischt, auch
   Tippfehler und Nicht-Befehle):
   `{"text":"kannst du mir 5 fackeln machen","lang":"de","intent":"craft","slots":{"n":"5","item":"minecraft:torch"}}`
   und Negativbeispiele mit `"intent":"none"` (Smalltalk, mehrstufige Aufträge, Fragen).
   `/aibrain intent "<text>"` gibt `ParseResult` als JSON aus (ohne Ausführung).
   `scripts/test_intent.py` ruft das Java-Testartefakt nicht live auf, sondern liest die Ausgabe des
   Unit-Tests `IntentCorpusTest` (`build/reports/intent_corpus.json`). Darin stehen Präzision,
   Abdeckung und Verwechslungsmatrix.

## Akzeptanzkriterien
- [ ] AC1 `IntentCorpusTest` über `scripts/intent_corpus.jsonl` (≥ 200 Zeilen): **Präzision ≥ 98 %**
  (unter allen Treffern mit `confidence ≥ 0,8` sind Intent und Slots korrekt), **Abdeckung ≥ 70 %**
  der Zeilen mit `intent ≠ none`, und **0** Treffer mit `confidence ≥ 0,8` bei `intent:"none"`.
- [ ] AC2 Laufzeit: Median < 1 ms pro Satz (10.000 Sätze im Test < 2 s).
- [ ] AC3 Bench mit `pipeline=rules` auf B1, B2, B3, B4, B5, B6, B8 (deutsche und englische
  Prompts aus `bench_tasks.json`, je 5 Läufe): `llm.calls == 0` in ≥ 90 % der gültigen Läufe,
  Erfolgsquote ≥ TOK-2-Werte (Skill direkt) − 5 Prozentpunkte.
- [ ] AC4 „stop" und „status" kosten in jeder Pipeline 0 LLM-Calls (Prüfung `usage.jsonl` hat dafür
  keine Zeile mit `llm.calls > 0`).
- [ ] AC5 Fallback: „hol 10 holz vom hügel hinter dem haus" geht an die Pipeline `plan` (Log
  `TaskRouter fallback plan reason=low_confidence 0.6`). Keine Ausführung mit falschem Plan.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/intent/IntentParserTest.java` (Tabellen je Regel,
  Zahlwörter, Sprache), `NormalizerTest.java`, `IntentCorpusTest.java` (Korpus, Bericht).
- **Live:** `/aibrain pipeline rules`; `python3 scripts/bench.py --task B1-wood-10,B6-torches-8 --variant C --lang mix --reps 5`;
  `python3 scripts/rcon.py 'aibrain intent "folge mir"'`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Regex-Regeln + Lexikon + Confidence-Schwelle, LLM-Fallback | 0 Tokens, < 1 ms, nachvollziehbar, leicht erweiterbar per JSON | deckt nur bekannte Muster; Pflege des Lexikons | jetzt; Kern für die häufigsten 10–20 Befehle |
| B Decision Model als Intent-Klassifikator (TOK-6, Typ `choice`) | versteht freie Formulierungen, sehr günstig | Slots (Zahl, Item) müssen trotzdem Regeln extrahieren; Extra-Dienst, Latenz | als Experiment D in TOK-8; ggf. zwischen A und LLM schalten |
| C Kleines lokales Klassifikationsmodell (fastText/Embedding + kNN über Korpus) | robust gegen Umformulierungen | Training/Pflege, Abhängigkeit | wenn Abdeckung von A < 60 % bleibt |
| D Plan-Cache allein (TOK-4) | lernt automatisch aus Erfolgen | erster Aufruf kostet immer, keine Vorab-Garantie | ergänzt A |
| E Alles ans LLM | einfach | Kosten | nur Fallback |

**Was wäre, wenn …**
- … der Satz zwei Aufträge enthält („hol holz und dann stein") → Regeln erkennen nur Einzelbefehle.
  Ein `und`/`then` mit zwei Verben senkt die Confidence auf 0,5 → Fallback `plan`. Später optional:
  Aufteilen an Konjunktionen, wenn beide Teile ≥ 0,9 erreichen.
- … ein Item-Wort mehrdeutig ist („holz": Stämme oder Bretter?) → Lexikon legt den Standard fest
  (`#logs`). „bretter" ist eigenes Wort. Ein Item ohne Lexikontreffer → Fallback, keine Raterei.
- … der Spieler „töte den zombie" sagt und kein Zombie im Umkreis ist → Plan wird ausgeführt,
  `attack` meldet `no target within 32`. Antwort per Vorlage, kein LLM.
- … der Spieler Ironie oder eine Frage schreibt („soll ich holz holen?") → Fragezeichen und
  Modalverben (soll/should/kannst?) am Satzanfang machen den Text zu einer Frage → `intent:none` →
  Fallback.
- … ein Mod-Item gemeint ist („hol 5 kupferkabel") → kein Lexikontreffer → LLM-Fallback. Gelernte
  Zuordnungen aus erfolgreichen LLM-Plänen dürfen als Vorschlag in `config/aibrain/intent/learned.json`
  landen und werden erst nach 3 Erfolgen aktiv (?).

## Risiken und offene Fragen
- Deutsche Umgangssprache und Tippfehler. Die Abdeckung von 70 % ist eine Schätzung (?) und wird nach
  dem ersten Korpus nachjustiert.
- Der Chat-Eingang selbst (Ansprache per Name, Rechte nach VISION §3) ist nicht Teil dieser Story.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
