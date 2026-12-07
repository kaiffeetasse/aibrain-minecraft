# TOK-7 · Prompt- und Kontext-Diät: weniger Schemas, knappe Beobachtungen, Zustand statt Verlauf, Cache-Treffer

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | M–L (2–4 Tage) |
| **Abhängig von** | TOK-1 (Messung von Prompt-Tokens und Cache-Treffern). Abgestimmt mit AI-1 (stabiler Präfix, Modellwahl) und AI-3 (`PromptBuilder` mit Teilbudgets; TOK-7 setzt das Gesamtbudget) |
| **Quelle** | Auftrag des Projektinhabers; AI-1 Schritt 6 („Kürzen von Verlauf und Tool-Ergebnissen ist Sache von TOK-7"); AI-3 Schritt 9 |
| **Status** | offen |

## User Story
Als Projektinhaber möchte ich, dass jeder verbleibende LLM-Aufruf nur das enthält, was für den nächsten
Schritt nötig ist, und dass der Anbieter-Cache möglichst oft trifft. So sinken die Kosten auch dort,
wo das LLM weiter in der Schleife arbeitet.

## Ausgangslage (Ist-Zustand)
- `AgentController.sendRequest()` schickt bei **jedem** Schritt alle 34 Tool-Schemas
  (`REGISTRY.schemas()`; ~10.400 Zeichen Beschreibungstext, also ~3.000–3.500 Tokens (?)) und den
  Systemprompt (~4.000 Zeichen, ~1.100 Tokens (?)). Dazu kommen Recherche-, Memory- und Guide-Tools,
  die für „hol 10 Holz" nie gebraucht werden.
- `trimmedHistory()` hält System + Auftrag fest und schiebt dann ein **gleitendes Fenster** der letzten
  `maxHistoryMessages` (40) Nachrichten. Sobald der Verlauf länger ist, ändert sich ab Nachricht 3 bei
  jedem Schritt der Anfang des Fensters. DeepSeek cached nur **exakt gleiche Präfixe**
  („A + C kann ein gespeichertes A + B nicht treffen", <https://api-docs.deepseek.com/guides/kv_cache>,
  abgerufen 2026-12-07). Ab dem Moment trifft der Cache nur noch System + Auftrag (+ Tools (?)).
- Tool-Ergebnisse gehen ungekürzt zurück (z. B. `scan_blocks` mit vielen Positionen). `withState`
  hängt nach jeder Aktion `state:{pos,held,health,food}` an, auch wenn sich nichts geändert hat.
- `max_tokens` steht auf 4096 (`AIBrainConfig.maxTokens`). Output-Tokens kosten ein Vielfaches der
  Input-Tokens (DeepSeek-Preise siehe AI-1).
- Der Systemprompt enthält Abschnitte (RESEARCH, LEARNING, MULTI-STAGE), die doppelt sind
  („RESEARCH AND LEARNING" wiederholt „GUIDES/LEARNING") und für einfache Aufgaben nicht gebraucht werden.

## Ziel (Soll-Zustand)
- Pro Aufruf gehen nur die Tool-Gruppen mit, die zur Aufgabe passen. Weitere Gruppen lädt das Modell
  bei Bedarf mit einem Meta-Tool nach.
- Tool-Ergebnisse sind gekürzt und normiert. Der Zustand steht in einem kompakten Block, kein
  unverändertes Wiederholen.
- Der Verlauf ist **append-only mit Verdichtungspunkten**: Der Präfix bleibt über viele Schritte gleich
  (Cache), und alle K Schritte wird einmal deterministisch verdichtet.
- Ein Prompt-Budget pro Aufruf wird eingehalten und gemessen.

## Umsetzung
1. **Tool-Gruppen** `agent/ToolProfiles.java` (neu); `ToolRegistry.register` bekommt einen Gruppennamen:
   | Gruppe | Tools |
   |---|---|
   | `core` (immer) | `get_state`, `inventory`, `move_to`, `gather_wood`, `mine_resource`, `obtain_item`, `craft`, `place_block`, `chat`, `finish`, `load_tools` |
   | `combat` | `attack`, `shoot`, `find_entities`, `collect_items`, `eat`, `equip` |
   | `build` | `build_box`, `place_block`, `mine_block`, `scan_blocks` |
   | `world` | `scan_blocks`, `mine_block`, `mine_nearest`, `use_block`, `container`, `drop`, `interact_entity`, `enter_portal` |
   | `knowledge` | `guide_search`, `guide_read`, `recall_skills`, `list_skills`, `recall` |
   | `research` | `web_search`, `fetch_url`, `github_file`, `list_mods` |
   | `learning` | `save_skill`, `remember` |
   Startgruppen: aus dem TOK-5-Intent (`gather` → core, `fight` → core+combat, `build` → core+build,
   unbekannt → core+world+knowledge). Meta-Tool `load_tools(groups:[…])` fügt Gruppen ab dem
   **nächsten** Aufruf hinzu, und zwar **hinten**, damit der bisherige Präfix gleich bleibt. Schemas
   werden innerhalb einer Aufgabe nie entfernt (Cache).
2. **Kurze Beschreibungen**: Jede Tool-Beschreibung ≤ 160 Zeichen, Parameter-Beschreibungen ≤ 60.
   Lange Hinweise (z. B. Etappen bei `move_to`) wandern in die Fehlermeldung des Tools, wo sie
   gebraucht werden. Prüfung per Unit-Test.
3. **Systemprompt neu gliedern** (`agent/PromptBuilder` aus AI-3; falls noch nicht da, hier anlegen):
   Basisprompt ≤ 450 Tokens (Koordinaten, Arbeitsweise, Regeln, Finish). Blöcke `GUIDES`, `LEARNING`,
   `RESEARCH` nur, wenn deren Tool-Gruppe aktiv ist. Doppelte Abschnitte entfallen. Kein Zeitstempel
   und keine wechselnden Werte im Systemprompt (Cache).
4. **Beobachtungs-Kompressor** `agent/ObservationCompressor.java` (rein, testbar):
   - Ergebnis-JSON: Felder mit `null`/leeren Listen entfernen; Positionslisten auf die nächsten 8
     Einträge kürzen, plus `"more":n`; Koordinaten als ganze Zahlen; Strings > 300 Zeichen kürzen
     (`…(+n chars)`); Höchstlänge je Ergebnis `context.maxResultChars` (1.200).
   - `state:` nur anhängen, wenn sich `pos` um ≥ 2 Blöcke, `health`, `food` oder `held` geändert hat.
     Sonst `state:=`.
5. **Verdichtung statt gleitendes Fenster** (`AgentController.buildRequest`):
   - Nachrichten werden nur angehängt. Erreicht der Teil nach dem Präfix `context.compactEvery`
     (Default 12) Tool-Runden **oder** überschreitet die geschätzte Prompt-Größe `context.maxPromptTokens`
     (Default 6.000), wird **einmal** verdichtet: Ältere Runden werden durch eine deterministische
     Zusammenfassung ersetzt (`agent/WorkingMemory.java`), die letzten `context.keepRecent` (4) Runden
     bleiben.
   - `WorkingMemory` (ohne LLM) enthält: Auftrag, erledigte Teilziele (aus `ok:true`-Ergebnissen von
     Skills), Inventar-Änderung seit Start, letzte 3 Fehler mit `stopped`/`error`, bekannte Orte
     (Werkbank, Ofen, gefundene Ressourcen), Todesfälle. Format (≤ 350 Tokens):
     ```
     PROGRESS (summarised, steps 1-24):
     done: gather_wood +12 logs; obtain_item crafting_table placed at 10,64,-3
     inventory delta: +8 planks, +4 stick, +1 wooden_pickaxe
     failed: mine_resource stone -> no_tool (needs wooden_pickaxe) [step 9, fixed step 11]
     places: table 10,64,-3; stone outcrop 18,63,2
     ```
   - Danach ist der neue Präfix wieder stabil, bis zur nächsten Verdichtung.
   - Das ersetzt `trimmedHistory`. `maxHistoryMessages` bleibt als harte Notgrenze.
6. **Antwortlänge**: `max_tokens` je Phase aus Config `context.maxTokens`:
   `{"LOOP":600,"TRANSLATE":500,"REPAIR":600,"VERIFY":200}` (Default; alter Wert 4096 nur für
   `finish` mit langem Bericht nicht nötig). Systemprompt-Regel: „Reply with tool calls only, no prose
   unless chatting." Wenn AI-1 Denkmodus nutzt: Reasoning-Tokens getrennt messen; für LOOP-Schritte
   `thinking: disabled` als Experiment (?).
7. **Anbieter-Caching prüfen und nutzen**: DeepSeek cached automatisch, ohne Opt-in, und meldet
   `prompt_cache_hit_tokens`/`prompt_cache_miss_tokens`. Die Lebensdauer ist nicht garantiert
   („wenige Stunden bis Tage") (Quelle oben). Offen und mit TOK-1 zu messen: ob das `tools`-Feld Teil
   des gecachten Präfixes ist und in welcher Reihenfolge der Anbieter Tools und Nachrichten
   serialisiert (?). Testaufbau: zwei identische Anfragen hintereinander, dann eine mit einer
   zusätzlichen Gruppe am Ende → `cacheHit` vergleichen. Ergebnis in `docs/LEARNINGS.md`.
8. **Budget-Durchsetzung und Messung**: `PromptBuilder` schätzt Tokens (`chars/3.5`, kalibriert gegen
   `usage.prompt_tokens` aus TOK-1; der Faktor wird pro Modell in `telemetry/calibration.json`
   gelernt). Überschreitung führt zu Verdichtung (Schritt 5), nie zum stillen Abschneiden des
   Auftrags. `usage.jsonl` bekommt je Aufgabe `context:{"compactions":2,"avg_prompt":4100,
   "max_prompt":5900,"cache_hit_ratio":0.78,"tool_groups":["core","combat"]}`.
9. **Schalter**: `context.diet` (`true`/`false`, Default `false` bis TOK-8 entscheidet), damit
   Variante A und „A + Diät" im Bench vergleichbar sind.

## Akzeptanzkriterien
- [ ] AC1 Unit: `ObservationCompressorTest` (Kürzung, `state:=`, Höchstlänge), `WorkingMemoryTest`
  (Zusammenfassung aus einer aufgezeichneten Ergebnisfolge, ≤ 350 geschätzte Tokens),
  `BuildRequestPrefixTest`: Zwischen zwei Verdichtungen ist der serialisierte Präfix jeder Anfrage
  ein exakter Präfix der nächsten (Byte-Vergleich). `ToolDescriptionLengthTest`: alle Beschreibungen
  ≤ 160 Zeichen.
- [ ] AC2 Bench Variante A mit `context.diet=true` gegen A ohne Diät (B1–B8, je 5 Läufe):
  Median **Prompt-Tokens pro Call ≥ 50 % niedriger**, Median **USD pro Aufgabe ≥ 60 % niedriger**,
  Erfolgsquote ≥ A − 5 Prozentpunkte.
- [ ] AC3 Cache: Über alle Calls ab Schritt 3 in AC2 gilt `cacheHit / prompt ≥ 0,7` (Median je
  Aufgabe). Ohne Diät wird derselbe Wert zum Vergleich berichtet.
- [ ] AC4 Kein Kontextverlust: Labor `torch-light` und `furnace-smelt` mit Diät, je 3 Läufe: kein Lauf
  endet mit einer Antwort wie „no explicit task was given" (LEARNINGS „Aufgabe fiel aus dem
  Kontextfenster"); Erfolgsquote ≥ ohne Diät.
- [ ] AC5 Der Messbefund zu „Tools im Cache-Präfix ja/nein" (Schritt 7) steht mit Zahlen in
  `docs/LEARNINGS.md`.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/ObservationCompressorTest.java`, `WorkingMemoryTest.java`,
  `BuildRequestPrefixTest.java`, `ToolProfilesTest.java`, `ToolDescriptionLengthTest.java`.
- **Live:** `bench.py --task all --variant A --reps 5` mit `context.diet=false` und `true` (Schalter per
  `/aibrain config context.diet true` oder Config + Neustart (?)); `bench.py --report`. Cache-Versuch aus
  Schritt 7 als `scripts/cache_probe.py` (zwei bis drei direkte API-Aufrufe, Ausgabe `usage`).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Tool-Gruppen + Kompressor + append-only mit deterministischer Verdichtung | großer Effekt, kein Zusatz-Call, Cache-freundlich | mehr Logik im Controller; Verdichtung kann Details verlieren | jetzt |
| B LLM fasst den Verlauf zusammen | bessere Zusammenfassung | kostet selbst Tokens und Latenz | nur wenn `WorkingMemory` nachweislich Wichtiges verliert |
| C Tool-Vorauswahl per Decision Model (dev.to-Demo: ~2/3 weniger Chat-Tokens) | lernt die Gruppen | Extra-Dienst, Latenz (TOK-6) | als Experiment in TOK-6/TOK-8 gegen die Intent-Regeln |
| D Nur gleitendes Fenster kleiner machen | trivial | zerstört den Cache-Präfix weiter, Kontextverlust | nicht empfohlen |
| E Anbieter mit explizitem Cache-Steuerfeld (Cache-Breakpoints) | planbare Treffer | Anbieterwechsel, andere Preise | wenn DeepSeek-Treffer < 50 % bleiben (AI-1 regelt Anbieter) |

**Was wäre, wenn …**
- … das Modell ein Tool braucht, das nicht geladen ist → Es ruft `load_tools`, oder es ruft das Tool
  direkt (Name aus dem Gedächtnis). Dann führt der Controller es trotzdem aus, wenn es registriert ist,
  und lädt die Gruppe für den nächsten Aufruf nach. Gezählt wird `tool_group_miss`.
- … die Verdichtung eine wichtige Koordinate verliert → `places` in `WorkingMemory` sammelt alle
  Koordinaten aus `ok:true`-Ergebnissen von `place_block`, `build_box` und `craft` (Werkbank). Fehlt
  trotzdem etwas, zeigt AC4 das; dann `keepRecent` erhöhen.
- … die Kosten trotz Diät steigen → häufigste Ursache sind mehr Schritte (das Modell sucht, weil
  Information fehlt). Der Bericht zeigt `llm.calls` neben `avg_prompt`. Steigen die Calls um mehr als
  20 %, wird die betroffene Kürzung zurückgenommen.
- … DeepSeek den Cache früh verwirft (Lebensdauer nicht garantiert) → Treffer schwanken zwischen
  Läufen. Deshalb misst AC3 den Median über Calls innerhalb einer Aufgabe, nicht über Tage.

## Risiken und offene Fragen
- Ob `tools` zum Cache-Präfix zählt (?), entscheidet, ob Gruppen-Nachladen am Ende den Cache bricht.
- Mit TOK-4 (Pipeline `plan`) fallen die meisten Schleifen-Calls ohnehin weg. TOK-7 lohnt vor allem
  für komplexe Aufgaben, die auf `loop` zurückfallen, und für Variante A/E im Vergleich.
- Abgrenzung: AI-1 wählt das Modell, AI-3 liefert Skill-Blöcke mit Teilbudget, TOK-7 setzt
  Gesamtbudget, Verlauf und Tool-Auswahl.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
