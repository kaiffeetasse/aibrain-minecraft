# CMP-4 · Gute Gewohnheiten (S1) als deterministische Habits ohne LLM

| Feld | Wert |
|---|---|
| **Epic** | CMP – Companion-Kern |
| **Priorität** | P1 |
| **Horizont** | H2 (Stufe S1, siehe `docs/VISION.md` §2 und `docs/CURRICULUM.md` S1) |
| **Aufwand** | XL, aufgeteilt in **CMP-4.1** Engine + Licht + Rückweg (M), **CMP-4.2** Gefahren: Kies/Lava, nie senkrecht (M), **CMP-4.3** Aufräumen + Nachpflanzen (L) |
| **Abhängig von** | – (CMP-2 optional für Basis/Heimatpunkt; TOK-2 optional für Baumfällen, siehe Abgrenzung) |
| **Quelle** | VISION §2 „Gewohnheiten: feste Regeln im Code, ohne LLM", CURRICULUM S1 (Verhalten, Prüfung), KNOWN_ISSUES #2 („gräbt einzeln nach unten"), #23 (fremde Bauten), CAPABILITIES (`torch-light` PASS) |
| **Status** | offen |

## User Story
Als Mitspieler möchte ich, dass der Companion wie ein erfahrener Spieler nebenbei Gänge
ausleuchtet, den Rückweg markiert, nicht in Lava oder Kies gräbt, nie senkrecht nach unten
gräbt, hinter sich aufräumt und Bäume nachpflanzt. Ich muss es ihm nicht sagen, und es kostet
keine LLM-Schritte.

## Ausgangslage (Ist-Zustand)
- **Licht:** Der Bot setzt Fackeln nur, wenn das LLM `place_block minecraft:torch` aufruft
  (Labor `torch-light` PASS, 20:02). Beim Graben mit `move_to` (`WalkTask.dig`) entstehen
  stockdunkle Gänge.
- **Graben:**
  - `Navigator.Rules` kennt `digThrough` (gleiche Höhe) und `digUp` (Stufe hoch), aber **keine
    Kante nach unten**. Ein Ziel tiefer als 3 Blöcke ist per `move_to` nur über vorhandene
    Höhlen erreichbar.
  - Das LLM weicht dann auf `mine_block` unter den eigenen Füßen aus. KNOWN_ISSUES #2: „gräbt
    dann einzeln nach unten", Lauf 4: „Schacht bis y47 gegraben".
  - `MineBlockTask.findStandSpot` wählt als letzte Option `target.above()`, also genau das
    Senkrecht-Graben.
- **Gefahren:**
  - `NavTerrain.breakCost` liefert `-1` bei `lavaBeside` und Fluid über dem Block, und
    `digThrough` meidet fallende Blöcke über dem Kopf. Das gilt **nur für Routen**.
  - `MineBlockTask`/`BlockBreaker.start` prüfen weder Lava hinter dem Block noch Kies darüber.
  - `WalkTask.dig` erkennt Lava erst **nach** dem Abbau (`fail("lava at …")`).
- **Aufräumen:** nicht vorhanden. `mine_nearest minecraft:oak_log` lässt nicht erreichbare
  Stämme stehen (schwebende Baumreste), und Oberflächenlöcher bleiben offen.
- **Hook-Punkte:**
  - Alle Abbauvorgänge laufen über `bot/BlockBreaker.java` (`start`, `tick`, `cancel`), alle
    Schritte über `WalkTask.tick`.
  - Platzieren an beliebiger Fläche geht mit `PlaceBlockTask.tryPlaceAt(bot, target, item)`,
    Fackeln craften mit `CraftingHelper.craft(bot, Items.TORCH, n)` (2×2, ohne Werkbank).
  - Der `AgentController` liest das Tool-Ergebnis aus `TaskManager.lastFinishedTask()`. Jeder
    Zusatz-Task würde dieses Ergebnis verfälschen (siehe Schritt 2).

## Ziel (Soll-Zustand)
Eine `HabitEngine`, die an festen Hook-Punkten im Task-System mitläuft und S1-Regeln
deterministisch anwendet. Jede Gewohnheit lässt sich einzeln an- und ausschalten (Config und
Befehl), zählt ihre Anwendungen und meldet sie im Tool-Ergebnis. Das Messziel aus CURRICULUM S1:
**Nach 1 h Arbeit gibt es keinen Gangblock mit Licht 0, kein offenes Loch und keinen schwebenden
Baumrest (RCON).**

### Abgrenzung zu TOK-2 und TOK-3
| | **CMP-4 Habits** | **TOK-2 Makro-Skills** | **TOK-3 Reflexe** |
|---|---|---|---|
| Auslöser | Nebenwirkung einer laufenden Aktion (Schritt, Abbau, Task-Ende) | Aufruf durch das LLM als Tool (z. B. `stripmine`) | Gefahr durch Mobs/Schaden während einer Aufgabe |
| Dauer | 1 Tick (Fackel, Veto) oder kurze Nacharbeit im Leerlauf | Mehrstufig, eigenes Ergebnis | Unterbricht und setzt fort |
| Beispiel | Fackel alle ~11 Blöcke, Lava-Veto, Baumrest fällen | Branch-Mining, Baum komplett fällen, Feld anlegen | Zombie abwehren, vor Creeper fliehen, essen |

- Habits rufen keine LLM-Tools auf und kämpfen nie.
- Schaden durch Lava, die schon fließt, und Mobs gehören zu TOK-3. CMP-4 verhindert nur, dass
  der Bot die Gefahr **aufgräbt**.
- Existiert in TOK-2 ein Makro `fell_tree`, nutzt die Aufräum-Gewohnheit dessen Task
  (`HabitQueue.submit(new FellTreeTask(...))`) statt eigener Logik.
- TOK-2-Makros laufen über dieselben Hooks (`BlockBreaker`, `WalkTask`) und bekommen die
  Habits damit automatisch.

## Umsetzung
### CMP-4.1 Engine, Licht im Gang, Rückweg-Markierung
1. **Paket `gg.kai.aibrain.habits`:**
   - `Habit.java` (Interface):
     ```java
     String id();                                    // "torches", "return_markers", "hazard_check", "no_vertical_dig", "cleanup", "replant"
     default Verdict beforeBreak(HabitContext c, BlockPos pos, BlockState state, BreakCause cause) { return Verdict.ALLOW; }
     default void afterBreak(HabitContext c, BlockPos pos, BlockState old, BreakCause cause) {}
     default void afterStep(HabitContext c, BlockPos fromFeet, BlockPos toFeet) {}
     default void onTaskFinished(HabitContext c, BotTask task, TaskManager.Origin origin) {}
     ```
   - `Verdict` ist ein Record `(boolean allow, String reason)`.
   - `BreakCause` ist ein Enum `{ PATH_DIG, MINE_TARGET, HABIT, OTHER }`.
   - `HabitContext`: `bot`, `level`, `HabitConfig`, `HabitCounters`, `home()`. `home()` liefert
     CMP-2 `primaryBase().center`, sonst den Startpunkt der aktuellen Agenten-Aufgabe, sonst
     die Spawn-Position.
   - `HabitEngine.java` (statisch): `register(Habit)`, `beforeBreak(...)` (erstes DENY gewinnt),
     `afterBreak`, `afterStep`, `onTaskFinished`, `tick(server)`.
     `counters()` → `{"torches":3,"lava_sealed":1,"vetoes":{"no_vertical_dig":2},…}`.
     `drainResultFor(BotTask)` liefert die Zähler seit Task-Start für das Tool-Ergebnis.
   - `HabitConfig.java`: liest `config/aibrain.json` → `habits` (siehe Schritt 12).
   - `HabitTrail.java`: Append-only-Log `config/aibrain/habits/<bot>-trail.jsonl`. Eine Zeile pro
     Ereignis:
     `{"t":"2026-12-07T10:00:00Z","ev":"corridor|torch|hole|hole_filled|tree|tree_cleared|veto|seal|replant","dim":"…","pos":[x,y,z],"habit":"…","detail":"…"}`.
     Grundlage für die RCON-Prüfung (Positionen), nicht der Beweis selbst.
2. **Hook-Punkte und Task-Herkunft:**
   - `BlockBreaker.start(bot, pos)` bekommt die Überladung `start(bot, pos, BreakCause cause)`.
     Sie ruft zuerst `HabitEngine.beforeBreak` auf. Bei DENY: `fail(bot, "habit " + id + ": " + reason)`,
     Rückgabe `false`. `WalkTask.dig` übergibt `PATH_DIG`, `MineBlockTask` übergibt `MINE_TARGET`.
   - `BlockBreaker.tick` ruft `HabitEngine.afterBreak` in dem Tick auf, in dem der Block weg ist.
   - `WalkTask.tick` merkt sich `lastFeet` und ruft bei jeder Änderung von `bot.blockPosition()`
     `HabitEngine.afterStep(lastFeet, now)` auf.
   - `TaskManager` braucht die Herkunft von Tasks (`Origin { AGENT, MODE, HABIT, COMMAND }`).
     Diese API kommt aus TOK-3/CMP-1. Ist sie noch nicht da, baut CMP-4 sie mit denselben
     Signaturen: `submit(task, origin)`, `lastFinishedTask(origin)`.
   - Neu ist die **`HabitQueue`** (FIFO, max. 32). `TaskManager.tick` nimmt einen Habit-Task
     nur, wenn `current == null`, die Haupt-Queue leer ist und
     `!AgentController.isActing() && !AgentController.isSuspended()`. Das ist z. B. die
     LLM-Denkpause von 2–10 s oder der Leerlauf.
   - Ein neuer `AGENT`/`MODE`/`COMMAND`-Task bricht einen laufenden Habit-Task ab
     (`cancel`). Der Habit-Task geht dann mit seinem Restzustand zurück an den Anfang der
     `HabitQueue`. Habit-Tasks müssen dafür idempotent sein (prüfen den Weltzustand neu).
   - Ergebnis an den Agenten: `WalkTask`, `MineBlockTask` und `MineNearestTask` hängen an ihr
     `resultJson` das Feld `"habits":{…}` aus `HabitEngine.drainResultFor(this)` an
     (Beispiel `"habits":{"torches":2,"vetoes":[]}`). Fehlen Fackeln, steht dort
     `"torches_missing":true`.
3. **Habit `torches` (Licht im Gang).** Regel in `afterStep`:
   - Gilt, wenn `level.getBrightness(LightLayer.SKY, toFeet) <= skyLightMax` (7), also
     überdacht, Gang oder Höhle. Die Tageszeit spielt keine Rolle.
   - Platziert wird, wenn `level.getBrightness(LightLayer.BLOCK, toFeet) <= placeAtBlockLight`
     (3) **und** seit der letzten eigenen Fackel ≥ `minStepsBetween` (3) Schritte vergangen
     sind. Rechnung: Fackel = 14, −1 pro Block. Bei Licht 3 ist die letzte Fackel 11 Blöcke weg.
     Daraus folgen Abstände von 10–12 Blöcken im geraden Gang (CURRICULUM S1). Der
     Mindestabstand fängt die verzögerte Lichtberechnung ab.
   - Ort: zuerst Wandfackel im Kopf-Feld `toFeet.above()` an der Wand auf der **Markierungsseite**
     (Schritt 4). Fehlt dort eine feste Wand, die andere Seite. Dann Bodenfackel auf `toFeet`
     (feste Fläche darunter). Fackeln haben keine Kollision und blockieren den Gang nicht.
   - Neue Hilfsmethode
     `PlaceBlockTask.tryPlaceAgainst(AIBrainPlayer bot, BlockPos target, Item item, Direction supportSide)`
     setzt den Block nur an diese Stützfläche. Sie nutzt denselben `useItemOn`-Pfad wie
     `tryPlaceAt` und gibt `true` zurück, wenn der Zielblock danach `#minecraft:wall_torch`/`torch` ist.
   - Vorrat: Hat der Bot keine Fackeln, aber Kohle oder Holzkohle und Stöcke, crafted er
     `CraftingHelper.craft(bot, Items.TORCH, 1)` (4 Stück). Sonst setzt er `torches_missing`,
     legt einen Trail-Eintrag an und geht weiter. Kein Abbruch, das wäre schlechter als dunkel.
   - Mit `reserve` (Default 0) behält der Bot N Fackeln für Aufträge zurück.
4. **Habit `return_markers` (Rückweg):**
   - Markierungsseite = **links** in Laufrichtung, solange die Distanz zu `home()` wächst
     (hinein). Sie wird **rechts**, wenn sie schrumpft (Rückweg). So hängen alle eigenen Fackeln
     beim Hineingehen links und beim Heimweg wieder an derselben Wand (CURRICULUM S1 „Rückweg").
   - Links von Richtung (dx, dz) ist (dz, −dx): Blick Ost (1,0) → links Nord (0,−1).
   - An einem Abzweig, also einer Richtungsänderung um 90° bei Himmelslicht ≤ 7, setzt der Bot
     zusätzlich eine Fackel an der neuen Gangöffnung, unabhängig vom Lichtwert.
   - Den ersten überdachten Schritt nach Oberfläche speichert er als Wegpunkt
     `kind=mine "Eingang <n>"` (CMP-2, falls vorhanden) und als Trail-Eintrag `corridor`.

### CMP-4.2 Gefahren: Kies/Lava-Check, nie senkrecht graben
5. **Habit `hazard_check`** in `beforeBreak`, für alle Ursachen außer `HABIT`:
   - **Lava:**
     - Ist einer der 5 Nachbarn von `pos` (alle außer der Seite zum Bot) Lava (`FluidTags.LAVA`)
       oder fließende Lava, gilt **DENY** `lava behind <x,y,z>`.
     - Liegt die Lava in einer erreichbaren Zelle und hat der Bot einen Füllblock aus
       `fillers` im Inventar, wird stattdessen **abgedichtet**: Ist die Lavazelle vom Bot aus
       erreichbar, kommt ein Füllblock hinein (`tryPlaceAt`), danach `ALLOW`.
     - Nach DENY setzt `WalkTask` den Fehler `cannot dig …: habit hazard_check: lava behind …`.
       Der Navigator plant dann neu, `NavTerrain.breakCost` meidet die Zelle schon wegen
       `lavaBeside`.
   - **Lava im Gang** (in `afterStep`): Ist eine 6er-Nachbarzelle von Fuß- oder Kopf-Feld
     Lava, wird sie mit einem Füllblock verschlossen, falls vorhanden. Sonst gibt es einen
     Trail-Eintrag `seal` mit `detail:"no filler"`.
   - **Kies/Sand:**
     - Ist ein Block über `pos` (bis 4 hoch) ein `FallingBlock` und steht der Bot in dessen
       Fallsäule (gleiches x/z wie `pos` oder `pos` ist sein Kopf-Feld), gilt **DENY**
       `falling block above, mine from the side`.
     - Steht der Bot daneben, gilt ALLOW. Danach (`afterBreak`) wartet `WalkTask` schon die
       Settle-Zeit ab.
     - Fällt nach dem Abbau des untersten Kiesblocks nichts nach, obwohl darüber Kies lag, ist
       **unter** dem Block ein Hohlraum. Es gibt einen Trail-Eintrag `veto` mit
       `detail:"void below gravel"`, und die Zelle bekommt für 600 Ticks die Navigationskosten
       `-1` (`HabitEngine.avoid(pos)`, abgefragt in `NavTerrain.breakCost`/`dangerous`).
6. **Habit `no_vertical_dig`:**
   - In `beforeBreak`: `pos.equals(bot.blockPosition().below())` und der Bot steht darauf
     (`onGround`) → **DENY**
     `never dig straight down; move_to a lower target, the navigator digs a staircase`.
   - Ausnahme: Blöcke, die der Bot selbst als Säule gesetzt hat (`HabitEngine.placedByHabit`,
     z. B. aus CMP-4.3) und Ackerboden/Pfad (Teilblöcke).
   - `MineBlockTask.findStandSpot`: Die Rückfallebene `target.above()` entfällt bei aktivem Habit.
   - Neue Navigator-Kante **`digDown`** (Treppe nach unten, in `Navigator.Rules.enterCost` nach
     `digUp`):
     - Zug von `from` auf den Achsen-Nachbarn `to` mit `to.y == from.y - 1`.
     - Abzubauen sind `to.above(2)`, `to.above()`, `to` (soweit nicht passierbar).
     - Bedingungen: `t.solid(to.below())`, nicht `dangerous`, kein `falls(to.above(3))`, keine
       Lava neben den drei Zellen.
     - Kosten `1.0 + 0.5 + breakCost`. In `plan()` die Rekonstruktion in derselben Reihenfolge
       ergänzen (walk → digThrough → digUp → digDown).
   - Damit ist `move_to` zu einem Ziel 20 Blöcke tiefer eine Treppe. Für das LLM kommt eine
     Zeile in `systemPrompt()` dazu:
     „To go down, call move_to with a lower target; never mine the block under your feet."

### CMP-4.3 Aufräumen und Nachpflanzen
7. **Habit `cleanup` – schwebende Bäume:**
   - In `afterBreak` mit `state.is(BlockTags.LOGS)` und Ursache ≠ `HABIT`:
     - Per BFS werden verbundene Stämme derselben Art gesucht (26er-Nachbarschaft, max. 64,
       Radius 6).
     - Ein Baum ist es nur, wenn ≥ 1 `LeavesBlock` mit `PERSISTENT=false` den Cluster berührt.
       Spielergesetztes Laub ist persistent, deshalb werden keine Spielerbauten gefällt
       (KNOWN_ISSUES #23).
   - Bleiben Stämme übrig, kommt `TreeCleanupTask(clusterPositions)` mit Origin `HABIT` in die
     `HabitQueue` (bzw. das TOK-2-Makro `fell_tree`, falls vorhanden):
     - Er baut jeden Reststamm per `MineBlockTask` (Cause `HABIT`) ab.
     - Ist ein Stamm nicht erreichbar (höher als Reichweite 4,5), baut er eine Säule aus
       Füllblöcken unter sich (`placedByHabit`) und baut sie danach wieder ab (?). Das ist der
       Vanilla-„Pillar-Jump". Er nutzt `BotActions.stepToward` mit Zielhöhe +1, wie
       `climbVertically`; im Labor prüfen.
     - Ergebnis: Trail-Einträge `tree` und `tree_cleared`.
   - Blätter verrotten von selbst, wenn kein Stamm im Abstand ≤ 6 bleibt, deshalb gibt es keinen
     Blattabbau.
8. **Habit `cleanup` – Löcher und Krater:**
   - **Eigene Oberflächenlöcher:** Ein Abbau mit Ursache ≠ `HABIT`, bei dem
     `level.canSeeSky(pos.above())` gilt und `pos.y <= Heightmap MOTION_BLOCKING_NO_LEAVES - 1`
     an (x, z) vor dem Abbau lag, ergibt einen Trail-Eintrag `hole`.
   - In `onTaskFinished` mit Origin `AGENT` (und am Agenten-Ende) kommt `FillHolesTask` in die
     `HabitQueue`.
   - `FillHolesTask` füllt alle noch offenen eigenen Löcher (Zelle Luft, darunter fest) mit
     Erde, sonst mit einem Füllblock. Das passiert von unten nach oben und höchstens
     `maxBlocksPerRun` (64) pro Lauf.
   - Ausgenommen sind Zellen, die zu einem `corridor`-Eingang gehören, oder Zellen mit einem
     Pfadschritt der letzten 200 Ticks (Weg, den der Bot noch braucht).
   - **Krater:** Ein Mixin auf die Explosion auf dem Server (`ServerExplosion`/`Explosion#explode` (?))
     zeichnet Zentrum und Radius auf, wenn das Zentrum im Basisradius (CMP-2) oder ≤ 16 Blöcke
     vom Bot liegt.
   - `CraterFillTask`:
     - Die Sollhöhe ist der Median der Heightmap auf dem Ring r+1…r+2.
     - Gefüllt werden Luftzellen im Radius bis zur Sollhöhe −1 mit Erde, von unten nach oben.
     - Niemals Zellen über der Sollhöhe.
     - Gilt nur bei `craters` = `base` (Default) bzw. `seen`.
9. **Habit `replant`:**
   - In `afterBreak`:
     - Bei einem Stamm mit `to.below()` aus `#minecraft:dirt` (Basis des Stamms) setzt der Bot
       am Ende von `TreeCleanupTask` bzw. sofort einen passenden Setzling
       (`oak_log → oak_sapling`, Zuordnung als Map, Mangroven/Pilze ausgenommen).
     - 2×2-Bäume (Dunkle Eiche, Riesen-Fichte/-Tropenbaum) werden nur bepflanzt, wenn ≥ 4
       Setzlinge da sind (?).
   - Bei ausgewachsenen Feldfrüchten (`CropBlock#isMaxAge`, Rote Bete eingeschlossen) auf
     `farmland` wird im selben Tick dieselbe Frucht aus dem Inventar gesetzt (Weizensamen,
     Karotte, Kartoffel, Rote-Bete-Samen) mit `tryPlaceAgainst(..., Direction.DOWN)`.
   - Fehlt das Saatgut, gibt es einen Trail-Eintrag `replant` mit `detail:"no seed"`.

### Konfiguration und Bedienung (alle Teilstories)
10. **Config** `config/aibrain.json`, Defaults werden von `AIBrainConfig.load` geschrieben:
    ```json
    "habits": {
      "enabled": true,
      "torches":        { "enabled": true, "skyLightMax": 7, "placeAtBlockLight": 3, "minStepsBetween": 3, "autoCraft": true, "reserve": 0 },
      "return_markers": { "enabled": true, "markJunctions": true },
      "hazard_check":   { "enabled": true, "sealLava": true,
                          "fillers": ["minecraft:cobblestone","minecraft:cobbled_deepslate","minecraft:dirt","minecraft:netherrack"] },
      "no_vertical_dig":{ "enabled": true },
      "cleanup":        { "enabled": true, "trees": true, "surfaceHoles": true, "craters": "base", "maxBlocksPerRun": 64 },
      "replant":        { "enabled": true, "saplings": true, "crops": true }
    }
    ```
11. **Befehle:**
    - `/aibrain habits` → eine Zeile je Habit: `HABIT torches on placed=12 missing=0`, …
    - `/aibrain habits <id> on|off` → schreibt die Config (`AIBrainConfig.save`).
    - `/aibrain habits trail` → Pfad und Zeilenzahl des Trails.
    - Web-Allowlist: `^aibrain habits( [a-z_]{3,20} (on|off))?$`.
    - Chat-Schalter („Max, keine Fackeln") laufen über den Parser aus CMP-1 als Ausbau (?), nur
      für `owner`.
12. **Leistung:** `afterStep`/`beforeBreak` lesen nur Nachbarzellen (O(1)). Der Baum-BFS ist auf
    64 Knoten begrenzt. `HabitEngine.tick` macht nichts außer der Queue-Übergabe.

## Akzeptanzkriterien
Testwelt im Docker-Stack, Aufbau per Setup-Befehlen (nur Test-Harness). Licht-Probe pro Zelle:
`execute positioned <x> <y> <z> if predicate {condition:"minecraft:location_check",predicate:{light:{light:{min:1}}}} run time query gametime`
(Inline-Prädikat (?), sonst Datapack-Prädikat `aibrain_test:lit`). `location_check.light` prüft
die kombinierte Helligkeit. Unter Tage ohne Himmelslicht ist das das Blocklicht (?).
- [ ] **AC1 Licht im Gang:**
  - Aufbau: `fill X Y Z X+44 Y+4 Z+4 minecraft:stone` (dunkler Block, Dach geschlossen), Bot im
    Zugang bei `X-1 Y+1 Z+2`, `/aibrain goto X+40 Y+1 Z+2` (Bot gräbt 1×2-Gang), 16 Fackeln
    im Inventar.
  - Licht: Alle 41 Fußzellen `X..X+40, Y+1, Z+2` bestehen die Licht-Probe (41/41).
  - Anzahl: Der Score `minecraft.used:minecraft.torch` von Max ist zwischen 3 und 5.
  - Seite: Jede gesetzte Wandfackel ist `minecraft:wall_torch[facing=south]` an der Nordwand
    (links beim Gehen nach Osten), geprüft per `execute if block … minecraft:wall_torch[facing=south]`
    an den Trail-Positionen.
- [ ] **AC2 Rückweg:**
  - Ablauf: Danach `/aibrain goto X-1 Y+1 Z+2` zurück, alle Fackeln vorher per
    `fill … air replace minecraft:wall_torch` entfernt.
  - Prüfung: Neue Wandfackeln hängen wieder an der **Nordwand**
    (`wall_torch[facing=south]`), also rechts in Laufrichtung West.
- [ ] **AC3 Lava:**
  - Aufbau: Im Gangverlauf von AC1 `setblock X+20 Y+1 Z+3 minecraft:lava` hinter einer Steinwand.
  - Prüfung: Der Lauf ist entweder `arrived` und `X+20 Y+1 Z+3` ist ein Füllblock (Lava
    abgedichtet), oder `arrived=false` mit Fehler `habit hazard_check: lava behind`. In beiden
    Fällen gilt `execute if block X+20 Y+1 Z+2 minecraft:lava` → `Test failed`, und
    `data get entity Max Health` ist ≥ 18.
  - Wiederholung mit Kies: `setblock` von 3 Kies über einer Gangzelle. Der Score
    `minecraft.custom:minecraft.damage_taken` von Max steigt um 0.
- [ ] **AC4 Nie senkrecht:**
  - Ablauf: Scoreboard `aibfall` mit Kriterium `minecraft.custom:minecraft.fall_one_cm`, dann
    `/aibrain goto <x+12> <y-20> <z>` in natürlichem Gestein.
  - Prüfung: Der Bot kommt an (Position per `data get entity Max Pos`), der `aibfall`-Score von
    Max ist ≤ 150, `minecraft.custom:minecraft.deaths` steigt um 0.
  - Zusätzlich: `/aibrain mine <bx> <by-1> <bz>` direkt unter den Füßen liefert
    `FAIL … habit no_vertical_dig`, und der Block ist weiter fest (`execute if block … minecraft:air` → `Test failed`).
- [ ] **AC5 Schwebende Bäume und Nachpflanzen:**
  - Ablauf: `/aibrain task "Hol 10 Eichenstämme"` in einem Wald (Labor-Seed).
  - Prüfung: Für jede Trail-Position `tree` (Stammbasis) findet
    `execute if block <x+dx> <y+dy> <z+dz> #minecraft:logs` im Bereich dx,dz ∈ [−2,2],
    dy ∈ [0,12] keinen Treffer (0 von 300 Zellen). An der Stammbasis steht
    `#minecraft:saplings`, wenn der Bot Setzlinge hatte (`execute if block`).
- [ ] **AC6 Löcher:** Nach einer Aufgabe, bei der Erde an der Oberfläche abgebaut wurde
  („Hol 16 Erde"), sind alle Trail-Positionen `hole` 60 s nach Aufgabenende nicht mehr Luft
  (`execute if block <pos> minecraft:air` → `Test failed`).
- [ ] **AC7 Krater:**
  - Ablauf: Basis gesetzt (CMP-2), Bot im Modus `guard` (CMP-1), Testharness zündet am
    Basisrand einen Creeper (`summon minecraft:creeper … {Fuse:0}`). Vorher zählt das Skript
    die Luftzellen unter der Ring-Sollhöhe im Radius 4.
  - Prüfung: 120 s danach liegen höchstens 2 Luftzellen unter der Sollhöhe.
- [ ] **AC8 Stunden-Test (CURRICULUM S1):**
  - Ablauf: 1 h `work`-Modus mit Jobs „Holz", „Stein", „Kohle", Arbeitsbereich ≤ 64 Blöcke.
  - Prüfung: Alle `corridor`-Zellen im Trail bestehen die Licht-Probe, alle `hole`-Zellen sind
    zu, alle `tree`-Basen frei von Reststämmen. Das Ergebnis steht als `habits-1h` in
    `state/runs.jsonl` mit Zählern.
- [ ] **AC9 Schalter:** `/aibrain habits torches off` → Wiederholung von AC1 setzt 0 Fackeln
  (Score unverändert). `on` stellt es wieder her. Die Config-Datei enthält den Wert.
- [ ] **AC10 Agenten-Ergebnis unverfälscht:** Unit-Test: Ein `HABIT`-Task, der zwischen zwei
  Agenten-Aktionen läuft, ändert `lastFinishedTask(AGENT)` nicht.

## Testplan
- **Unit (`src/test/java/gg/kai/aibrain/habits/`):**
  - `TorchRuleTest`: reine Funktion
    `shouldPlace(skyLight, blockLight, stepsSinceLast, cfg)` und
    `markSide(dir, distGrowing)` für alle 4 Richtungen.
  - `HazardRuleTest`: Fake-Terrain mit Lava an jeder Seite, Kies über Bot bzw. daneben.
  - `NoVerticalDigTest`.
  - `NavigatorDigDownTest`: in `NavigatorTest`-Manier, Ziel 10 tiefer ergibt nur
    Treppenschritte mit dy = −1 und je ≤ 3 Abbauzellen. Keine Kante mit dx=dz=0 und dy<0.
  - `TreeClusterTest`: persistentes Laub = kein Baum.
  - `CraterTargetTest`: Sollhöhe aus Ring-Median.
  - `HabitQueuePreemptTest`.
  - `HabitConfigTest`: Defaults und Teil-Config.
- **Live:** neues Skript `scripts/habits_test.py` mit AC1–AC7 als einzelne Szenarien
  (Setup per `fill`/`setblock`/`summon`, Prüfungen per `condition()` aus `lab.py`, Trail aus
  `docker/mc-data/config/aibrain/habits/<bot>-trail.jsonl`). AC8 als neues Laborszenario
  `habits-1h` in `scripts/lab.py` `SCENARIOS`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Habits als Java-Hooks in `BlockBreaker`/`WalkTask` + `HabitQueue` für Nacharbeit | Wirkt bei jedem Task und Makro, kein LLM, deterministisch prüfbar | Eingriff in Kernklassen, Vorrangregeln nötig | Jetzt |
| B: Regeln in den System-Prompt („setze alle 11 Blöcke eine Fackel") | Kein Code | Das LLM sieht keine Schritte innerhalb von `move_to`, Kosten, unzuverlässig | Nie für S1 |
| C: Habits als eigene TOK-2-Makros, die das LLM aufruft (`light_corridor`) | Klare Trennung | Das LLM muss daran denken, das widerspricht „ohne dass man es sagen muss" | Für explizite Aufträge („leuchte die Mine aus") ergänzend |
| D: Nachlauf-Scanner, der periodisch die Umgebung prüft (dunkle Zellen, Löcher) und repariert | Fängt auch fremde Löcher | Teuer (Scan), kann Spielerbauten verändern (#23) | Nur `guard`-Modus an der eigenen Basis, später |

**Was wäre, wenn …**
- … **dem Bot die Fackeln ausgehen** und keine Kohle da ist? → Er gräbt weiter, setzt
  `torches_missing` im Tool-Ergebnis, legt einen Trail-Eintrag an und warnt einmal per Chat
  (CMP-3, `WARNING`). Das LLM entscheidet, ob es Kohle holt. Habits blockieren nie die
  Hauptaufgabe, außer bei Lebensgefahr (Lava, senkrecht).
- … **die Gewohnheit „nie senkrecht graben" das Ziel unerreichbar macht** (Ziel in einer 1×1-Röhre,
  kein Platz für eine Treppe)? → `move_to` liefert `no path`. Das Veto nennt den Ausweg. Nur der
  Owner kann per `/aibrain habits no_vertical_dig off` bewusst ausschalten. Die Ausnahme
  gilt nie automatisch.
- … **Aufräumen fremde Bauten trifft** (Holzhaus aus Stämmen, Spielergrube)? → Bäume zählen nur
  mit nicht-persistentem Laub, Löcher nur aus eigenem Trail, Krater nur aus beobachteten
  Explosionen. Spielergruben und -bauten fasst die Engine nie an. Restrisiko: Ein Spieler baut
  an einem natürlichen Baum weiter. Dann gilt die Schutzliste aus KNOWN_ISSUES #23 (BOT-Epic),
  die `beforeBreak` zusätzlich abfragt.
- … **ein Habit-Task läuft, wenn der Spieler etwas befiehlt oder ein Mob angreift**? → Ein neuer
  `AGENT`/`MODE`-Task oder eine TOK-3-Unterbrechung bricht ihn ab. Er kommt mit Restzustand
  zurück in die Queue und läuft im nächsten Leerlauf weiter.
- … **das Licht-Prädikat in 26.3 anders rechnet** (Himmelslicht nachts, `light` kombiniert)? →
  Prüfzellen liegen unter geschlossenem Steindach (AC1), dort ist Himmelslicht 0. Abweichungen
  in LEARNINGS notieren und die Probe auf ein Datapack-Prädikat oder einen Debug-Befehl
  `/aibrain light x y z` (liest `LightLayer.BLOCK`) umstellen.
- … **im Nether** gearbeitet wird? → `torches` gilt dort mit Fackeln weiter (Licht hilft kaum,
  CURRICULUM S1). `hazard_check` ist dort besonders wichtig. `replant` und Krater sind aus,
  weil es keine Setzlinge gibt und Ghast-Krater zu viele sind.

## Risiken und offene Fragen
- (?) Pillar-Jump mit dem kinematischen Körper (`AIBrainPlayer.applyMissingGravity`) ist nicht
  belegt. Notfalls nur Stämme in Reichweite fällen und Reste als `tree` mit
  `detail:"unreachable"` melden (AC5 dann nur für Bäume ≤ 6 Stämme Höhe).
- (?) Ein Mixin-Ziel für Explosionen in 26.3 (`ServerExplosion`) ist nicht verifiziert.
- `digDown` verändert den Navigator für **alle** Wege. Die Regression mit `NavigatorTest` und
  einem Survival-Lauf (`scripts/survival_test.py`) ist Pflicht.
- Entscheidung für den Projektinhaber: Sollen Habits standardmäßig **an** sein (Empfehlung: ja,
  außer Krater = `base`)? Sollen Laborläufe sie abschalten, um ältere Ergebnisse vergleichbar zu
  halten? Empfehlung: an lassen und `habits` im Lauf protokollieren.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: CAPABILITIES-Zeilen „Habits (S1)" je Teilstory mit Beleg und KNOWN_ISSUES #2
(„gräbt einzeln nach unten") schließen, sobald CMP-4.2 belegt ist.
