# BOT-1 · `shelter-night` reproduzierbar grün

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P0 |
| **Horizont** | H1 (siehe `docs/VISION.md`) |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – (BOT-7 nur, falls das Step-Budget doch zum Engpass wird) |
| **Quelle** | TODO P0-4, KNOWN_ISSUES #20, BACKLOG #1 |
| **Status** | **fertig 2026-12-07 (AC1–AC6 belegt)** — Fix A–D gebaut, drei `shelter-night`-Läufe hintereinander PASS mit exakter Mittelzelle (`distance 0.000`), Regressionen `wood-to-sword`/`kill-zombie-drops` PASS, 83 JUnit-Tests grün. Offen bleibt nur die Inhaber-Entscheidung zum Step-Budget (Risiken) — je 7 Agenten-Schritte (der erste Lauf nach Fix B: 11) |

## User Story
Als Projektinhaber möchte ich, dass der Bot im Szenario `shelter-night` mit einem einzigen
`build_box`-Aufruf eine geschlossene Hütte baut und danach sicher **auf der Mittelzelle** steht,
damit das Szenario dreimal hintereinander besteht und als Regressionstest taugt.

## Ausgangslage (Ist-Zustand)
`scripts/lab.py` (Szenario `shelter-night`) setzt den Boden ±4 Blöcke auf Erde, räumt darüber
Luft frei, nennt dem Agenten eine 3×4×3-Box um seine Füße (`fill_placeholders`: `x-1..x+1`,
`y-1..y+2`, `z-1..z+1`, `door=s`) und prüft mit `check_shelter()` die Zelle **`floor(Pos)`**:
Dach bei `y+2` zu, `y+3` offen, ≥3 von 4 Nachbarn auf `y+1` zu.

Belege aus `state/runs.jsonl` (Box z-Bereich jeweils `floor(start_z)-1 .. floor(start_z)+1`,
Tür auf `z = maxZ`):

| Lauf | Ergebnis | Endposition z | `floor(z)` | Bedeutung |
|---|---|---|---|---|
| 2026-12-06 18:09:57 | FAIL `walls 1/4 (W)` | −30.90 | −31 | Türzelle |
| 2026-12-06 18:12:20 | PASS | −31.06 | −32 | Mittelzelle, 0,06 vor der Grenze |
| 2026-12-06 20:08:28/29 | FAIL `walls 1/4 (W)` | −30.94 | −31 | Türzelle; Agent behauptete „inside at 96,131,-31“ |
| 2026-12-06 20:17:34 | FAIL `walls 2/4`, 255 Schritte | −27.86, y 129 statt 134 | – | Bot 4 Blöcke südlich und 5 tiefer, Step-Limit |
| 2026-12-06 21:20:08 | PASS, 30 Schritte | −31.06 | −32 | Mittelzelle, 0,06 vor der Grenze |

Alle Endpositionen nach dem „Hineinlaufen“ liegen 0,4–0,6 Blöcke vor der Zellmitte (−31.5).
Ob die Prüfung besteht, entscheidet damit der Zufall von ±0,1 Blöcken.

Betroffener Code:
- `bot/tasks/WalkTask.java`: `ARRIVE = 0.6`. Ein Wegpunkt gilt als erreicht, sobald die
  horizontale Distanz ≤ 0,6 ist, auch der **letzte**. `finish()` akzeptiert danach bis 1,0
  Blöcke Abstand zur Mitte des Zielblocks, also auch die Nachbarzelle.
- `bot/tasks/BuildBoxTask.java#enterBox`: Das Ziel ist
  `new BlockPos(mid, minY, mid)`. Das ist die **Bodenschicht** (Schale, nach dem Bau fest).
  Die Bedingung `!isAir(inside) → return true` greift deshalb immer, und der versprochene Gang
  „walks you inside when the shell is done“ (Tool-Beschreibung `door`) passiert nie.
- `BuildBoxTask`-Konstruktor: Sortiert wird pro Schicht nach `y` und dann nach **aufsteigender**
  Distanz zur Mitte. In der Dachschicht kommt die Mittelzelle zuerst. Ihre Nachbarn sind dann
  noch Luft, darunter ist der Kopf des Bots, also findet `PlaceBlockTask.tryPlaceAt` keine
  Fläche. Beleg: Lauf 18:12, Agent: „left 2 roof gaps (96,140,-32 and 96,140,-31), which I
  closed with two place_block calls. I then walked inside through the south doorway“. Das sind
  genau die Dachmitte und die Dachzelle über der Tür (darunter liegt Luft).
- `lab.py`: `shelter-night` hat **kein** `start_inventory`. Das Inventar überlebt die Läufe. Nach
  den `bow-from-spider`-Resets (zuletzt 05:19: `stick 24, wooden_sword 3`) hätte der nächste
  Shelter-Lauf **keine Erde**. `preflight` lehnt dann ab („not enough minecraft:dirt“), und
  der Task sagt gleichzeitig „Do not dig“.

## Ziel (Soll-Zustand)
- `build_box` mit Tür schließt die Hülle im ersten Aufruf ohne Lücken (`gaps:0`).
- Steht der Bot danach außerhalb, läuft er selbst auf die Innenzelle `(mid, minY+1, mid)`.
- Jede Ankunft auf dem **letzten** Wegpunkt endet in der Zielzelle, höchstens 0,25 von deren
  Mitte entfernt.
- Das Szenario startet immer mit genug Erde.

## Umsetzung
Vier Fixes in dieser Reihenfolge, **jeder einzeln** gebaut und live belegt (Projektregel: eine
Ursache pro Fix). Nach jedem Fix ein Labor-Lauf. Ändert sich das Fehlerbild nicht, ist die
nächste Hypothese dran.

1. **Fix A (Startinventar, Testaufbau)**: In `scripts/lab.py`, Szenario `shelter-night`,
   `"start_inventory": {"minecraft:dirt": 64}` ergänzen. `reset_inventory()` existiert bereits.
   Die Box braucht 21 Blöcke (34 Schalenzellen − 4 Türzellen − 9 Bodenzellen, die `setup` schon
   füllt). 64 reicht mit Reserve. Die Prüfungen bleiben unverändert.
2. **Fix B (Ankunft in der Zielzelle)** in `bot/tasks/WalkTask.java`:
   - Neue Konstante `FINAL_ARRIVE = 0.25`. In der `while`-Schleife gilt für
     `index == path.size() - 1` die Grenze `FINAL_ARRIVE` statt `ARRIVE`.
     `BotActions.stepStraight` meldet bei ≤ 0,25 bereits „erreicht“, also passt das zusammen.
   - Neue reine Methode `static boolean inGoalCell(double x, double y, double z, BlockPos goal)`:
     `Math.floor(x) == goal.getX() && Math.floor(z) == goal.getZ() && Math.abs(y - goal.getY()) <= 1.0`.
   - `finish()`: `arrived:true` nur bei `inGoalCell(...)`. Sonst den letzten Wegpunkt bis zu
     20 weitere Ticks anlaufen (`settleTicks`-ähnlicher Zähler `centreTicks`), danach `fail("stopped
     in cell … next to the goal …")`. Das Feld `"cell":[x,y,z]` kommt ins Ergebnis-JSON.
   - Wirkt auf `move_to`, `BuildBoxTask`, `PlaceBlockTask` und `MineBlockTask`, die alle
     `WalkTask` nutzen. Diese Tasks gehören deshalb in den Regressionstest (siehe Testplan).
3. **Fix C (Hineinlaufen)** in `BuildBoxTask#enterBox`:
   `inside = new BlockPos((minX + maxX) / 2, minY + 1, (minZ + maxZ) / 2)`, also die Fußzelle über
   dem Boden. Prüfung: Füße und Kopf sind Luft (`isAir`/`canBeReplaced`). Steht der Bot schon in
   `inside`, endet die Methode sofort mit `true`. `insideVolume()` als Abkürzung entfällt, denn auch
   die Türzelle liegt im Volumen. Ergebnis-JSON bekommt `"entered":true|false` und `"bot_cell"`.
4. **Fix D (Dach von außen nach innen)** im `BuildBoxTask`-Konstruktor:
   - Neue reine statische Methode
     `static List<BlockPos> buildOrder(int minX, int maxX, int minY, int maxY, int minZ, int maxZ, boolean hollow, String door)`.
     Schichten von unten nach oben. Unter dem Dach bleibt die bisherige Reihenfolge. In der
     Schicht `y == maxY` wird nach **absteigender** Distanz zur Mitte sortiert, Randzellen also
     zuerst, weil sie auf den Wänden aufliegen.
   - Zusätzlich je Zelle **ein** Nachversuch: Was in `tick()` in `unplaced` landet, wird einmal
     hinten in `queue` angehängt (`Set<BlockPos> retried`). Erst der zweite Fehlschlag zählt
     endgültig.

Keine neuen Tools und keine Schema-Änderung. Neu sind nur die Ergebnisfelder `entered`,
`bot_cell` (`build_box`) und `cell` (`move_to`).

**Korrekturen nach der Umsetzung (gemessen 2026-12-07 23:38–23:56):**

1. **`ARRIVE = 0.6` heißt im Code `ReachRule.HORIZONTAL = 0.6`** — `WalkTask` hatte die Konstante schon
   vorher ausgelagert. Fix B setzt deshalb eine eigene `FINAL_ARRIVE = 0.25` nur für den **letzten**
   Wegpunkt und prüft die Ankunft zusätzlich mit `inGoalCell()` (Spalte + Höhe), statt die globale
   Toleranz zu ändern — sonst wären Zwischenwegpunkte unerreichbar streng geworden.
2. **Der letzte Wegpunkt wird erst bei ≤ 0,25 verbraucht**, sonst hätte `finish()` die Zielzelle nur
   nachträglich geprüft, während der Index schon weitergelaufen wäre. Neu: `reached(int, bot)`.
3. **„In der richtigen Zelle" ist nicht „in der Zelle"**: Lauf 23:40 stand mit `z = 601.94` in der
   richtigen Zelle (floor 601), aber 0,44 von der Mitte — AC2 verlangt < 0,3. `enterBox()` akzeptiert
   die Position deshalb erst bei ≤ 0,25 Abstand zur Zellmitte und läuft sonst (auch aus derselben Zelle,
   Pfad `List.of(centre)`) auf den Mittelpunkt. Erst danach standen die drei Läufe exakt auf
   `600.5/601.5` (Distanz 0,000).
4. **Die Hülle eines 3×4×3 hat 34 Zellen, nicht 25** (36 − 2 Innenzellen); abzüglich vier Türzellen
   bleiben 30, abzüglich der neun von `setup` gefüllten Bodenzellen 21 zu setzende Blöcke. `build_box`
   meldet in allen Läufen `placed 21`, Inventar 64 → 43.
5. **Die Prüfliste `wood` in `lab.py` testete das Biom, nicht das Verhalten:** sie nannte nur Eiche und
   Schwarzeiche. Der Lauf 23:47:03 fällte sechs Fichten, craftete zehn Fichtenbretter und fiel trotzdem
   bei `wood` durch (`sticks` und `sword` grün). Neu: `check_gained_wood()` zählt jede `*_log`/`*_planks`/
   `*_wood`-Familie.

## Akzeptanzkriterien

- [x] AC1: Drei aufeinanderfolgende `python3 scripts/lab.py --id shelter-night`-Läufe stehen in
  `state/runs.jsonl` mit `passed:true`, `shelter` = `roof=closed · above roof=open · walls closed ≥3/4`,
  `alive` HP > 0. **Belegt 2026-12-07 23:42:23 / 23:42:47 / 23:43:22:** dreimal `RESULT: PASS`,
  `roof=closed at 600,103,599|600 · above roof=open · walls closed 3/4 (W,E,N)`, `HP 20`.
- [x] AC2: In allen drei Läufen gilt `floor(position.x) == floor(start.x)` und
  `floor(position.z) == floor(start.z)` (Mittelzelle); Abstand zur Zellmitte < 0,3, berechnet aus
  `position`. **Belegt:** Endposition = Startposition = `[600.5, 101.0, 599.5]` bzw. `[600.5, 101.0, 600.5]`
  in allen drei Datensätzen → `floor` gleich, `distance 0.000` (Nachrechnung in `scratch/verify_bot1.py`).
- [x] AC3: In allen drei Datensätzen steht `start_inventory_reset: {"minecraft:dirt": 64}`. **Belegt:**
  Feld in allen drei Zeilen, `inventory_start: {"minecraft:dirt": 64}`, `inventory` danach 43 Erde
  (21 verbraucht = 30 Hüllenzellen − 9 Bodenzellen, die `setup` füllt).
- [x] AC4: `logs/latest.log` enthält je Lauf genau eine Zeile `BuildBoxTask ok:` ohne `gap(s) left`.
  **Belegt:** Zeilen 108/193/274 (`23:41:59`, `23:42:33`, `23:42:58`) je `BuildBoxTask ok: queue empty,
  placed 21 blocks`; `grep -c "gap(s) left"` = 0 in diesem Serverstart.
- [x] AC5: Unabhängige Blockprobe nach einem Lauf. **Belegt 2026-12-07 23:44 (RCON, Lauf 23:43):**
  `execute if block 600 103 600 minecraft:dirt run time query gametime` → „The game time is 2003747 tick(s)“;
  dasselbe für die Türdach-Zelle `600 103 601`; Gegenprobe `600 102 601 minecraft:air` → ebenfalls „The game
  time is …“ (Tür offen); `data get entity AIBrain Pos` → `[600.5d, 101.0d, 600.5d]`.
- [x] AC6: Regression: `wood-to-sword` und `kill-zombie-drops` bleiben PASS (je ein Lauf), `./gradlew test` grün.
  **Belegt:** `kill-zombie-drops` PASS 2026-12-07 23:47:56 (`rotten_flesh +2`); `wood-to-sword` PASS
  2026-12-07 23:51:24 (nach Fix der Prüfliste, siehe Korrektur 5); `./gradlew build` → `BUILD SUCCESSFUL`,
  83 Tests / 16 Klassen / 0 Fehler.
  Hinweis: `commit` steht in diesen Datensätzen auf `e66e08b` — die Läufe liefen auf dem Arbeitsbaum
  mit den hier beschriebenen Änderungen vor dem Commit; die Prüfsumme des Jar ist der Beleg
  (`testserver-survival/mods/aibrain.jar`, 234.645 Bytes, 2026-12-07 23:38).

## Testplan
- **Unit** (`src/test/java/gg/kai/aibrain/bot/tasks/`):
  - `WalkArrivalTest`: `inGoalCell(96.5,137,-31.06, (96,137,-32))` → true;
    `(96.5,137,-30.94, …)` → false; `(96.9,137,-31.9, (96,137,-32))` → true; die y-Toleranz an
    beiden Grenzen.
  - `BuildOrderTest`: Für die Box `0..2 × 0..3 × 0..2` mit `door=s` liegen in der Dachschicht
    `(1,3,1)` und `(1,3,2)` hinter allen Ecken. Die Türzellen fehlen, und die Anzahl ist 30.
  - `EnterBoxTargetTest` (pure Hilfsmethode `interiorFeet(min…, max…)`) → `(mid, minY+1, mid)`.
- **Live, ohne LLM, deterministisch:**
  1. `aibrain spawn`, dann den `setup` des Szenarios von Hand per RCON. Bot-Position `X Y Z` per
     `data get entity AIBrain Pos`.
  2. Bot nach `X Y Z+3` schicken (`aibrain goto`), dann
     `aibrain buildbox X-1 Y-1 Z-1 X+1 Y+2 Z+1 minecraft:dirt s`.
  3. Erwartet: Log `BuildBoxTask ok`, `entered:true`, und `data get entity AIBrain Pos` liefert
     z in `[Z+0.25, Z+0.75]`.
  4. `aibrain goto X Y Z+2` aus der Hütte, dann `aibrain goto X Y Z` zurück. Erwartet: z in
     `[Z+0.25, Z+0.75]`. Das ist genau der Fall aus 20:08.
- **Live, Szenario:** dreimal `python3 scripts/lab.py --id shelter-night`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): Ankunft in der Zielzelle + `enterBox` auf `minY+1` + Dach außen→innen + Startinventar | Behebt die gemessenen Ursachen im Code, wirkt auch für Spieler-Aufgaben | `WalkTask` ist zentral, deshalb Regressionsrisiko | Standard |
| B: `check_shelter()` prüft die Zelle der Körpermitte ±0,3 statt `floor` | Ein Einzeiler | Weicht die Prüfung auf, und der Bot steht weiter auf der Türschwelle. Verstößt gegen TODO P0-4 („den Check nicht aufweichen“) | nie |
| C: Nur den Prompt ändern („stand exactly on x.5 z.5“) | Kein Code | Das LLM kann den Körper nicht präziser setzen als `WalkTask` | nie allein |
| D: Tür nach dem Hineinlaufen zumauern (`place_block` auf die Türzellen) | 4/4 Wände, die Prüfung wird robuster | Mehr Schritte, und die Aufgabe verlangt eine Tür | als spätere Erweiterung |

**Was wäre, wenn …**
- … Fix B andere Szenarien bricht (z. B. `move_to` auf eine Zelle, deren Mitte wegen einer
  Treppenstufe oder Schneeschicht nicht erreichbar ist) → `centreTicks` begrenzt den Versuch
  auf 20 Ticks. Danach kommt `arrived:false` mit `cell`, die Zielzelle wird nicht still
  akzeptiert. Schlägt `wood-to-sword` fehl, den Fix auf `BuildBoxTask.enterBox` beschränken
  (eigener Parameter `precise=true` in `WalkTask.route`) und das in `docs/LEARNINGS.md` notieren.
- … der Bot nach dem Bau trotz Fix C außerhalb steht, weil die Tür auf ein Hindernis zeigt (z. B.
  Ruinenportal) → `enterBox` meldet `shell built but no path inside`. Lab-Setup prüfen: Der
  `fill`-Bereich ±4 muss die Türseite freiräumen.
- … der Agent trotz erfolgreichem `build_box` weiter Blöcke setzt oder gräbt und die Hütte
  verlässt → `finish` der Box-Antwort um `"next":"stay inside, call finish"` ergänzen. Hilft das
  nicht, ist es ein Agentenproblem und gehört zu BOT-2 bzw. BOT-7. Den Lauf trotzdem protokollieren.
- … 64 Erde zu viel sind, weil Prüfungen später einen Zuwachs messen → `shelter-night` prüft
  keinen Zuwachs. Unkritisch.
- … das Step-Limit (200) wieder greift → mit den Fixes reichen laut Lauf 21:20 30 Schritte. Liegt
  ein Lauf über 100 Schritten, ist das ein neuer Befund. Dann den Log auswerten, nicht das Budget
  anheben (TODO nennt ≥ 250; das wird erst mit BOT-7 entschieden).

## Risiken und offene Fragen
- (?) Lauf 21:20 meldete laut Agent „ein `build_box`, Dach komplett“. Ob der Bot dabei innen
  stand, ist nicht belegt. Fix D könnte in Einzelfällen unnötig sein. Vor Fix D deshalb den Log
  `BuildBoxTask … unplaced` des Testaufbaus lesen.
- Die Tür ist zwei Zellen breit (`isDoor`, `midX` und `midX+1`). Liegt die Mittelzelle des
  Prüfskripts an der breiten Türseite, ist die Westwand neben `x+1` offen. Das hat keinen Einfluss
  auf die Mittelzelle `x`.
- Offene Entscheidung: Ob TODO P0-4 „Step-Budget ≥ 250“ trotzdem umgesetzt wird, entscheidet der
  Projektinhaber.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
KNOWN_ISSUES #20 schließen, TODO P0-4 als erledigt markieren.
