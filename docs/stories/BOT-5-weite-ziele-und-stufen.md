# BOT-5 · Weite Ziele in Etappen und diagonale 1-Block-Stufen

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage), zwei Teil-PRs (5a Diagnose + Etappen, 5b Diagonale) |
| **Abhängig von** | – (BOT-6 baut auf dem Ergebnis-Typ aus 5a auf) |
| **Quelle** | BACKLOG #16, BACKLOG #18, BACKLOG #12 (a) |
| **Status** | offen |

## User Story
Als Agent möchte ich mit `move_to` ein 90–128 Blöcke entferntes Ziel erreichen, mindestens aber
bis zum nächsten erreichbaren Punkt kommen, und an einer diagonal liegenden Stufe nicht hängen
bleiben, damit gefundene Mobs und Ressourcen auch erreichbar sind.

## Ausgangslage (Ist-Zustand)
- **BACKLOG #16** (Lauf 2026-12-07 00:58): `find_entities` meldete eine Spinne bei `140,133,-120`
  (≈ 97 Blöcke). `move_to` → `MoveToTask: no path from 96,128,-32 to 140,133,-120` nach < 1 s.
  Der Agent versuchte keine Etappe und grub sich ein. Der Hint von `find_entities` empfiehlt
  ausdrücklich „move_to calls of at most 128 blocks“.
- **BACKLOG #18** (Lauf 05:16): Bot in `102,137,-31`, Wegpunkt `103.5,138.0,-29.5` (x+1, z+1, y+1).
  81 Ticks lang 0,0 Blöcke Bewegung, drei Re-Plans mit demselben Wegpunkt. Weltprobe per RCON:
  `103,137,-30` fest, `103,138,-30` und `103,139,-30` Luft, also eine normale Stufe.
  Danach antwortete `/aibrain goto 104 138 -29` mit `no path` (2 Blöcke), obwohl 9 s vorher ein
  13-Wegpunkte-Plan von derselben Zelle gelang.
- Code:
  - `bot/Navigator.java`: `DEFAULT_NODES = 6000`, `MAX_RANGE = 128`, `goalRadius = 0`.
    `GridAStar.find` liefert nur `null`. „Budget aufgebraucht“ und „kein Weg existiert“ sind nicht
    zu unterscheiden.
  - `Navigator.Rules.walkCost`: Diagonale Kanten prüfen die Eckzellen nur auf **Zielhöhe** `y`
    (`isPassable(new BlockPos(x, y, fromZ))`), auch bei `dy = +1`. Bei einem diagonalen Aufstieg
    liegen die Ecken auf Fußhöhe `fromY` ungeprüft. Der 0,6 breite Körper stößt dort an.
  - `BotActions.stepStraight`: Die Stufenerkennung (`ahead` 0,35 voraus) arbeitet entlang der
    Bewegungsrichtung. Bei diagonaler Richtung und fester Eckzelle verweigert `fits()` den Schritt.
    `slideAlongWall` versucht beide Achsen, scheitert aber, wenn die Achse mit der freien Ecke
    keinen Höhengewinn braucht (Ziel-y liegt höher, `resolveStepY` hebt nur bei `targetY > currentY + 0.5`), (?).
  - `MoveToTask` plant mit `findRoute` (Graben erlaubt). Das vergrößert den Suchraum.

## Ziel (Soll-Zustand)
- `move_to` auf ein Ziel bis 128 Blöcke läuft in Etappen. Schlägt das fehl, nennt das Ergebnis
  den **letzten erreichbaren Punkt** und den Grund (`nodes_exhausted`, `unreachable`,
  `goal_not_standable`).
- Diagonale Aufstiege plant der Navigator nicht mehr. Stattdessen nimmt er zwei Achsschritte. Der
  Bot kommt aus `102,137,-31` auf `103,138,-30`.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
- **16-H1 Zielzelle nicht begehbar:** Die Spinne steht an einer Wand oder auf einem Baum
  (Spinnen klettern), und `goalRadius = 0` verlangt genau diese Zelle. A* sucht bis zum Deckel.
  *Bestätigung:* `isStandable(goal)` loggen (Schritt 1).
- **16-H2 Knotendeckel 6000** reicht für ~100 Blöcke Gelände mit Grabkanten nicht.
  *Bestätigung:* `expanded == maxNodes` im neuen Ergebnis.
- **18-H1 Diagonaler Aufstieg ist geplant, aber körperlich nicht ausführbar** (Eckzelle auf Fußhöhe
  fest). *Bestätigung:* RCON-Blockprobe der Ecken `103,137,-31` und `102,137,-30` am Ort, Unit-Test
  mit Fake-Terrain.
- **18-H2 `no path` für 2 Blöcke** = Deckel erschöpft (Graben erweitert die Suche). *Bestätigung:*
  dieselbe Diagnose wie 16-H2.

### 5a – Diagnose, Zielanpassung, Etappen
1. `util/GridAStar.java`: neue Methode
   `public static Result search(World world, Node start, Node goal, int maxNodes, int goalRadius)`
   mit `record Result(List<Node> path, Outcome outcome, int expanded, Node closest)`,
   `enum Outcome { FOUND, NODES_EXHAUSTED, NO_ROUTE, OUT_OF_BOUNDS }`. `closest` ist der Knoten mit
   kleinster Heuristik zum Ziel. `find(...)` bleibt als Wrapper (`search(...).path()`), damit
   bestehende Aufrufer und Tests unverändert laufen.
2. `bot/Navigator.java`: `public static Plan planDetailed(NavTerrain, BlockPos start, BlockPos goal, int maxNodes, boolean allowDig)`
   mit `record Plan(List<Step> steps, GridAStar.Outcome outcome, int expanded, BlockPos closest, BlockPos goalUsed)`.
   - **Zielanpassung (16-H1):** Ist `goal` nicht standable, wird die nächste standable Zelle im
     Würfel ±2 genommen (Abstand zum Original minimal, dann tiefstes y). `goalUsed` meldet sie.
     Ohne Kandidat: `outcome = NO_ROUTE` mit Text `goal_not_standable`.
3. `bot/tasks/MoveToTask.java`:
   - Distanz ≤ 32: wie bisher mit `DEFAULT_NODES`. Bei `NODES_EXHAUSTED` **ein** zweiter Versuch
     mit `20_000` Knoten (nur für kurze Ziele, misst 18-H2). Laufzeit im Log
     (`System.nanoTime`), Ziel < 50 ms (?).
   - Distanz > 32: **Etappen.** Leg-Ziel = Punkt auf der Strecke Start→Ziel im Abstand 24, y =
     `level.getHeight(MOTION_BLOCKING_NO_LEAVES, x, z)`, angepasst per Zielanpassung. Planen, gehen,
     wiederholen. Maximal `ceil(dist/24) + 2` Etappen. Scheitert eine Etappe mit
     `NODES_EXHAUSTED`/`NO_ROUTE`, wird zu `closest` gelaufen, falls ≥ 4 Blöcke näher am Ziel.
     Sonst Ende.
   - Ergebnis-JSON (Erfolg wie bisher plus Felder; Fehlschlag neu):
     `{"arrived":false,"reason":"nodes_exhausted|unreachable|goal_not_standable","legs_done":2,
     "last_reachable":[x,y,z],"remaining":41.3,"goal_used":[x,y,z],"error":"…"}`.
4. Tool-Beschreibung `move_to` in `CoreTools.moveTool()`: „Far goals are walked in legs. On
   failure `last_reachable` is the closest point reached; continue from there with a different
   route or report the blocker.“

### 5b – Diagonale Stufen (erst nach 5a, eigener Build)
1. `Navigator.Rules.walkCost`: Für `x != fromX && z != fromZ` **und** `dy != 0` → `return -1`.
   Diagonale nur auf gleicher Höhe. Aufstieg und Abstieg diagonal ersetzt A* durch zwei
   Achsschritte (Mehrkosten ≈ 0,6). Das ist die kleinste Änderung, die 18-H1 vollständig
   ausschließt.
2. Zusätzlich für gleich hohe Diagonalen: Eckzellen **auf Fuß- und Kopfhöhe** prüfen
   (`isPassable(x, y, fromZ)`, `isPassable(x, y+1, fromZ)`, analog für die andere Ecke). Der
   Kopfraum fehlt heute.
3. Keine Änderung in `BotActions` in diesem Schritt. Bleibt der Körper trotz Achsplan hängen, ist
   das ein neuer Befund für eine eigene Story.

## Akzeptanzkriterien
- [ ] AC1 (5a): `aibrain goto` auf ein Ziel 90–110 Blöcke entfernt (über Gelände, Ziel per
  `execute if block` als standable bestätigt). Log enthält ≥ 2 Zeilen `MoveToTask: leg …` und
  `WalkTask arrived`. Die Endposition laut `data get entity AIBrain Pos` liegt ≤ 1,5 Blöcke vom Ziel.
- [ ] AC2 (5a): `aibrain goto` auf eine unerreichbare Zelle (z. B. auf einer per `/setblock`
  gebauten Säule mitten in Wasser, Testaufbau dokumentiert). Das Ergebnis (`aibrain agent` bzw. Log
  `Task finished`) enthält `reason` und `last_reachable`. Der Bot steht laut RCON auf `last_reachable`.
- [ ] AC3 (5a): `aibrain goto` auf eine Zelle in einer Wand (nicht standable) → `goal_used` ≠ Ziel,
  `arrived:true` auf `goal_used`.
- [ ] AC4 (5b): Testaufbau `setblock X+1 Y Z+1 minecraft:dirt` (Stufe diagonal), Eckzelle
  `setblock X+1 Y Z minecraft:stone` (fest). `aibrain goto X+1 Y+1 Z+1` → `WalkTask arrived` und
  `Pos` y = Y+1. Vorher (Build ohne 5b) reproduziert derselbe Aufbau `stuck`. Das Vorher-Ergebnis
  steht in `docs/LEARNINGS.md`.
- [ ] AC5: Ein `bow-from-spider`-Lauf enthält keinen `move_to`, der mit `no path` endet, ohne
  `reason` zu nennen.

## Testplan
- **Unit:**
  - `GridAStarTest`: neues `search` liefert `NODES_EXHAUSTED` bei `maxNodes = 10` auf einer offenen
    Fläche, `NO_ROUTE` bei einem eingeschlossenen Ziel, und `closest` ist der Knoten mit kleinster
    Heuristik.
  - `NavigatorTest` (vorhandenes `FakeTerrain`): (a) diagonale Stufe mit fester Eckzelle → Pfad
    besteht nur aus Achsschritten, (b) Zielanpassung: Ziel in einem Block → `goalUsed` ist die
    Zelle darüber, (c) Diagonale mit Kopfhindernis wird abgelehnt.
  - `MoveToLegsTest` für die reine Leg-Berechnung `legTarget(start, goal, 24)`.
- **Live:** AC1–AC4 per RCON und `aibrain goto`, dann ein `lab.py --id bow-from-spider`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): Diagnose + Zielanpassung + Etappen über `closest`; Diagonal-Aufstieg verbieten | Klare Fehlertexte, kleine Planner-Änderung | Pfade werden minimal länger | Standard |
| B: Knotendeckel global auf 50 000 | Ein Einzeiler | Tick-Last (A* läuft im Server-Tick), verdeckt 16-H1 | nur als Messung, nicht als Fix |
| C: Hierarchischer Planer (Chunk-Graph, dann Feinplanung) | Skaliert auf 1000+ Blöcke | Großer Umbau | wenn Reisen > 128 Blöcke Standard werden (Vision H2) |
| D: Diagonale im Körper lösen (`stepStraight` nimmt die freie Achse) | Pfade bleiben kurz | Bewegungs-Code ist fehleranfällig (s. LEARNINGS 02:31) | nur wenn A messbar zu viele Umwege erzeugt |

**Was wäre, wenn …**
- … eine Etappe in einer Sackgasse endet (Schlucht) → `closest` bringt keinen Fortschritt
  (< 4 Blöcke näher). Ende mit `last_reachable` und `reason`. Der Agent kann dann eine andere
  Richtung oder BOT-6 (Lücken) nutzen.
- … das Etappenziel in nicht geladenen Chunks liegt → `getHeight` lädt synchron (?). Wenn das
  Tick-Spitzen > 50 ms erzeugt (Log `Can't keep up`), das Etappenziel auf geladene Chunks begrenzen
  (`level.hasChunkAt`).
- … das Ziel ein bewegtes Entity ist (Spinne) → `move_to` geht zur gemeldeten Position. Die
  Annäherung ans bewegte Ziel bleibt Aufgabe von `AttackTask` (≤ 24 Blöcke).
- … der zweite Versuch mit 20 000 Knoten den Server merklich bremst → im Log die Planungszeit
  prüfen. Liegt sie über 50 ms, auf 12 000 senken oder die Suche über mehrere Ticks verteilen
  (eigene Story).

## Risiken und offene Fragen
- (?) Ob das Verbot diagonaler Aufstiege andere Szenarien verlangsamt, ist ungemessen. Die Schrittzahl
  von `wood-to-sword` vorher/nachher vergleichen.
- Der Connector hat einen eigenen Pathfinder (`connector/mod`). Gleiche Änderung dort gehört ins
  CON-Epic.

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #16 und #18 schließen, BACKLOG #12 (a) mit AC2 belegen.
