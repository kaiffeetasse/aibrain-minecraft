# BOT-2 · Bauen über `build_box`, sobald Material im Inventar liegt

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | BOT-1 (Dach-Reihenfolge und `enterBox`, sonst misst diese Story Lücken aus `BuildBoxTask`) |
| **Quelle** | BACKLOG #1, LEARNINGS „Der Agent verifiziert einen Unterschlupf, der nicht steht“ |
| **Status** | offen |

## User Story
Als Spieler, der dem Bot „bau dir eine Hütte“ sagt, möchte ich, dass er mit dem vorhandenen
Material sofort `build_box` nutzt und die gemeldeten Restlücken gezielt schließt, statt Blöcke
einzeln ins Leere zu setzen oder zu graben, damit Bauaufträge in wenigen Schritten fertig werden.

## Ausgangslage (Ist-Zustand)
- **Ursprünglicher Befund** (BACKLOG #1, Lauf 2026-12-06 03:24): Startinventar `17 × birch_planks,
  44 × cobblestone`. In 200 Schritten kam **0** `build_box`, dafür 45 × `place_block` mit
  „no supporting face“ und ein Schacht von y=130 bis y=66.
- **Seither behoben:** `preflight` (Hang, Körper in der Box, Materialbedarf),
  `suggestBuildSite()`, `unreachable`/`unplaced` im Ergebnis, schneller Abbruch in
  `PlaceBlockTask` (BACKLOG #3). Im PASS-Lauf 11:10 kam der erste `build_box` bei Schritt 11.
- **Noch offen:**
  1. Die Messgröße aus BACKLOG #1 („`lab.py` zählt `build_box`-Aufrufe je Lauf“) fehlt.
     `scripts/lab.py#agent_steps_since` zählt nur `craft` (`first_craft_step`).
  2. `shelter-night` gibt dem Agenten die Box-Koordinaten vor (`fill_placeholders`). Ob der Agent
     **von sich aus** `build_box` wählt, misst derzeit kein Szenario.
  3. Den Nachsetz-Zweig hat kein Lauf erreicht (BACKLOG #1, 20:07: „Messgröße: `build_box`-Ergebnis
     mit `unreachable` ≠ leer, gefolgt von `place_block` auf genau diese Zellen“).
  4. Systemprompt (`AgentController.systemPrompt()`): Unter „HOW TO WORK“ steht `place_block` als
     Grundwerkzeug, `build_box` erst unter „MULTI-STAGE JOBS“.

## Ziel (Soll-Zustand)
Bei einer Bauaufgabe mit genug Material im Inventar kommt der erste `build_box` vor Schritt 20,
höchstens 4 `place_block` folgen, und zwar nur auf Zellen aus `gapPositions`, `unreachable` oder
`unplaced`. Das ist pro Lauf in `runs.jsonl` messbar.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
1. **Prompt/Tool-Gewichtung:** Das Modell nimmt das erstgenannte Grundwerkzeug (`place_block`).
   *Bestätigung:* neues Szenario `hut-free` (unten) 3× laufen lassen und `first_build_step`
   und `place_block_calls` vergleichen.
2. **Koordinatenrechnung:** Das Modell vermeidet `build_box`, weil es zwei Ecken berechnen muss.
   *Bestätigung:* im Log von `hut-free` nach `build_box refused` mit falscher Geometrie suchen
   („standing in a wall cell“, „covered“).
3. **Ablehnungen ohne Ausweg** (Lauf 09:22: 6 Ablehnungen, danach 247 manuelle Schritte). Durch
   `suggestBuildSite` weitgehend behoben. *Bestätigung:* Anteil `build_box refused` ohne
   „try the same box at“ im Log.

Schritte (erst messen, dann je eine Ursache):
1. **Messung** in `scripts/lab.py#agent_steps_since`: Rückgabe zu einem Dict erweitern:
   `{"steps", "first_craft_step", "first_build_step", "build_box_calls", "place_block_calls",
   "build_box_refused"}` (Zeilen `Tool build_box … -> task|immediate` und `build_box refused:`).
   `run_scenario()` schreibt alle Felder in den Datensatz, `write_progress()` bleibt unverändert.
2. **Neues Szenario** `hut-free` in `SCENARIOS`: Ziel „3×3-Hütte mit Tür an selbst gewähltem
   Ort“. Task ohne Koordinaten: „Build a small closed hut with a door next to you and stand
   inside it.“ `start_inventory: {"minecraft:cobblestone": 64}`, Setup wie `shelter-night`
   (flache Fläche), Prüfungen `alive` + `shelter`. Das Szenario misst Hypothese 1/2.
3. **Fix für Hypothese 1** (nur wenn Schritt 2 `first_build_step ≥ 20` oder
   `place_block_calls > 8` zeigt): In `systemPrompt()` unter „HOW TO WORK“ einen Punkt 5a:
   „Building anything larger than 3 blocks: call build_box once with the corners; use place_block
   only for cells that build_box reports in gapPositions/unreachable/unplaced.“ Dazu die
   `place_block`-Beschreibung in `CoreTools.placeTool()` um „for single blocks; use build_box for
   walls, roofs and huts“ ergänzen.
4. **Fix für Hypothese 2** (nur wenn Schritt 2 Geometriefehler zeigt): `build_box` bekommt optional
   `around_me=true` plus `width`, `height`, `door`. Daraus berechnet `CoreTools.buildBoxTool` die
   Ecken wie `lab.py#fill_placeholders` (x−1..x+1, y−1..y+2, z−1..z+1 bei width 3, height 4).
   Schema:
   `{"around_me":{"type":"boolean"},"width":{"type":"integer","description":"odd, 3-7"},"height":{"type":"integer","description":"4-6"}}`.
   `x1…z2` sind dann nicht mehr Pflicht (Validierung im Handler: entweder alle sechs Ecken oder
   `around_me`).
5. **Nachsetz-Zweig:** `BuildBoxTask.finish()` schreibt zusätzlich `"next_action"`. Es enthält eine
   fertige Liste `place_block x y z <item>` für höchstens 5 Zellen aus `unreachable ∪ unplaced ∪ gaps`,
   jeweils mit Standzelle (`MineBlockTask.findStandSpot`), sofern eine existiert.

## Akzeptanzkriterien
- [ ] AC1: `runs.jsonl` enthält für jeden neuen Lauf `first_build_step`, `build_box_calls`,
  `place_block_calls`, `build_box_refused` (Datensatzprüfung per `jq`).
- [ ] AC2: `hut-free` besteht 2 von 3 Läufen (`shelter`-Prüfung per RCON wie in `check_shelter`),
  mit `first_build_step < 20` und `place_block_calls ≤ 4` in jedem PASS-Lauf.
- [ ] AC3: In mindestens einem Lauf mit `gaps>0` oder `unreachable≠""` im `BuildBoxTask`-Log
  folgen `place_block`-Aufrufe genau auf diese Koordinaten (Log-Abgleich). Die Zellen sind danach
  laut `execute if block … minecraft:cobblestone` gefüllt.
- [ ] AC4: Kein Lauf von `hut-free` enthält ein `mine_block` unterhalb von `start.y - 1`
  (Logabgleich `Tool mine_block`, y-Koordinate).

## Testplan
- **Unit:** `scripts/test_lab_metrics.py` (neu): `agent_steps_since` auf einen fixen Log-Ausschnitt
  (Fixture mit 3 × `Tool place_block`, 1 × `build_box refused`, 1 × `Tool build_box … -> task`)
  liefert die erwarteten Zahlen. Java: `BuildBoxAroundMeTest` für die Eckenberechnung
  (reine Methode `cornersAround(BlockPos feet, int width, int height)`).
- **Live:** `python3 scripts/lab.py --id hut-free` dreimal, danach die Felder in
  `state/runs.jsonl` auswerten. Zusätzlich deterministisch:
  `aibrain buildbox` auf eine Box mit einer per `/setblock` vorbereiteten Lufttasche → Ergebnis
  enthält `next_action` mit genau dieser Zelle.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): erst messen (`hut-free`), dann Prompt bzw. `around_me` je nach Befund | Eine Ursache pro Fix, belegt | Zwei bis drei Laborläufe vor dem ersten Fix | Standard |
| B: Hartcodierter Guard im `AgentController`: ab 5 `place_block` ohne `build_box` die Antwort ersetzen durch „use build_box“ | Wirkt sofort | Bevormundet auch legitime Einzelblöcke (Fackeln, Brücken) | Nur wenn A nach 3 Läufen nichts ändert |
| C: Makro-Tool `build_shelter` (wählt Ort, Material, Tür, läuft hinein) | Sehr robust für genau diesen Fall | Ein weiterer Spezialfall, verdeckt die Fähigkeit „bauen“ | wenn Shelter-Bau Teil eines Survival-Makros wird (AI-Epic) |

**Was wäre, wenn …**
- … `hut-free` schon im ersten Lauf `first_build_step < 20` zeigt → Hypothese 1 ist widerlegt.
  Schritt 3 entfällt, das Ergebnis kommt nach `docs/LEARNINGS.md`, und es geht mit Schritt 5 weiter.
- … der Agent `around_me` nutzt, aber auf unebenem Boden steht → `preflight` lehnt wie bisher mit
  Ausweichvorschlag ab. Lehnt es dreimal hintereinander ab, ist das ein Gelände- und kein
  Toolproblem (dann BOT-6 bzw. das Lab-Setup prüfen).
- … das Material nicht reicht → `preflight` nennt den Fehlbetrag. Erwartet wird dann `mine_nearest`
  bzw. `ensure_item` vor dem nächsten `build_box`. Folgt stattdessen `place_block`, ist das ein
  Befund für den Prompt.
- … `next_action` vom Modell wörtlich in eine Schleife übernommen wird (gleiche Zelle, gleicher
  Fehler) → der bestehende Loop-Guard (`repeatsWithoutProgress`, 4 ×) greift. Zusätzlich lässt
  `next_action` Zellen weg, die bereits `unplaced` waren.

## Risiken und offene Fragen
- (?) Ob DeepSeek bei 30+ Tools die Reihenfolge im Prompt überhaupt gewichtet, ist ungeprüft. Genau
  das misst Schritt 2.
- `hut-free` ist von BOT-1 abhängig, solange die Dachmitte im ersten Durchgang offen bleibt.
- Offene Entscheidung: Soll `place_block` bei Bauaufgaben überhaupt gesperrt werden können
  (Option B)?

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #1 mit Messwerten aus drei `hut-free`-Läufen schließen.
