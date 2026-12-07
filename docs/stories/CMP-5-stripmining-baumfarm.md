# CMP-5 · Stripmining als Werkzeug und Baumfarm mit Nachpflanzen

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P1 |
| **Horizont** | H2 (siehe `docs/VISION.md` §2 und §7, Stufe S2) |
| **Aufwand** | L (Stripmining) + M (Baumfarm). Bei Bedarf als CMP-5a/CMP-5b schneiden |
| **Abhängig von** | TOK-2 (Makro-Skill-Rahmen), TOK-3 (Reflexschicht: Essen, Feinde); CMP-4.1/4.2 (Fackel-, Lava-, Kies-Habits) und CMP-4.3 (Nachpflanzen): Gibt es diese Habits schon, ruft der Task sie auf, statt die Regeln aus Schritt 3 doppelt zu bauen |
| **Quelle** | VISION §2 („`stripmine(y, länge, abstand)`"), CURRICULUM S2 (Höhen, Branch-Mining, Basis-Farmen) und S1 (Licht, Lava, Kies), TODO P2 „Fähigkeiten" |
| **Status** | offen |

## User Story
Als Spieler möchte ich dem Companion „hol Diamanten" oder „kümmer dich um Holz" sagen. Er soll dann wie ein erfahrener Spieler effizient Gänge auf Y −54 graben bzw. eine Baumfarm anlegen und abernten. Damit bekomme ich mehr Erz pro Minute und hinterlasse keine kahlen, dunklen oder gefährlichen Stellen.

## Ausgangslage (Ist-Zustand)
- `mine_nearest` (`src/main/java/gg/kai/aibrain/bot/tasks/MineNearestTask.java`) findet Blöcke mit `BlockScan.nearest()` (`util/BlockScan.java`). Der Scan durchsucht einen Würfel **durch Wände hindurch**, also wie X-Ray. Für Erz ist das kein Spielerverhalten (VISION: „keine Cheats").
- Es gibt kein Gangmuster und keine Lava- oder Kiesregeln beim Abbau. Fackeln setzt der Agent nur auf Zuruf (Labor `torch-light`). Der Abstieg erfolgt laut KNOWN_ISSUES #2 („gräbt einzeln nach unten") senkrecht, obwohl CURRICULUM S1 senkrechtes Graben verbietet.
- `NavTerrain.breakCost()` (`bot/NavTerrain.java`) verbietet schon das Graben neben horizontaler Lava (`lavaBeside`). Das gilt aber nur für den Pfadplaner, nicht für gezielten Abbau.
- Bäume werden mit `mine_nearest #minecraft:logs` Stamm für Stamm gefällt. Es gibt kein Nachpflanzen, und schwebende Kronen bleiben zurück (CURRICULUM S1 „Aufräumen").
- Im Labor (`scripts/lab.py`, `SCENARIOS`) gibt es kein Szenario für Erz-Effizienz oder Baumfarm.

## Ziel (Soll-Zustand)
- Das LLM ruft **einen** Makro-Skill `stripmine` auf (TOK-2-Stil). Der Task steigt per Treppe ab, gräbt Haupt- und Seitengänge mit Wandstärke `wall` und baut **sichtbare** Erzadern ganz ab. Er dichtet Lava ab, leuchtet Gänge und angeschnittene Höhlen aus und kehrt zum Start zurück.
- Ein zweiter Makro-Skill `tree_farm` pflanzt Setzlinge im Raster, fällt reife Bäume vollständig und pflanzt an derselben Stelle nach.
- Beides ist ohne LLM über `/aibrain tool …` startbar und im Labor deterministisch prüfbar.

## Umsetzung

**Schritt 0 · Gemeinsame Infrastruktur (identisch in CMP-5 bis CMP-12; wer zuerst umsetzt, baut sie, alle anderen nutzen sie unverändert)**
1. **Makro-Skills nach TOK-2:** Jedes neue Tool ist ein deterministischer `BotTask` in `gg.kai.aibrain.bot.tasks`. Das LLM wählt nur Tool und Parameter. Ist der TOK-2-Rahmen noch nicht da, wird das Tool wie heute per `ToolRegistry.tool(...)` registriert und später ohne Änderung des JSON-Schemas in den TOK-2-Rahmen verschoben (?).
2. **Reflexe nach TOK-3:** Die Tasks bauen keine eigenen Ess- oder Kampfreflexe. Sie müssen unterbrechbar sein: Zustand liegt in Feldern, und `tick()` setzt nach einer Pause sauber fort. So kann die Reflexschicht sie anhalten. Bis TOK-3 da ist, gilt eine Übergangsregel: Ist ein Feindmob ≤ 6 Blöcke entfernt, bricht der Task mit `stopped:"hostile"` ab. Fachliche Sicherheitsregeln (Lava, Kies) bleiben im Task.
3. **Tool-Klassen:** Jede Story legt `src/main/java/gg/kai/aibrain/agent/tools/<Name>Tools.java` mit `public static void register(ToolRegistry registry)` an und registriert sie im `static`-Block von `AgentController` (neben `CoreTools.register`).
4. **Debug-Befehl ohne LLM:** In `command/BotCommands.java` kommt `/aibrain tool <name> <json>` hinzu (greedy String). Der Befehl parst das JSON, ruft `AgentController.registry().get(name).call(bot, args)` und schickt bei `isImmediate()` das JSON als Feedback. Sonst geht er per `TaskManager.submit(task)` weiter, und das Ergebnis steht in `aibrain status` hinter `Last OK {…}`. Dafür bekommt `AgentController` die Methode `public static ToolRegistry registry()`.
5. **Ergebnis-Konvention:** Jedes JSON hat `ok` (bool). Bei Abbruch kommen `stopped` (Code) und `error` (Satz) dazu. Zahlen bleiben Zahlen, Item-IDs sind voll qualifiziert.
6. **Labor-Helfer in `scripts/lab.py`:**
   - `_START_POS: tuple[int,int,int] | None`: in `run_scenario()` nach dem Setup per `position()` gesetzt, ganzzahlig abgerundet (wie `_START_INV`). Positionsabhängige Checks lesen den Wert erst beim Aufruf.
   - `stat_get(obj: str) -> int`: `scoreboard players get AIBrain <obj>`, Regex `has (\d+)`, fehlend = 0. Das Objective legt das Szenario-Setup an (`scoreboard objectives remove <obj>`, dann `scoreboard objectives add <obj> <kriterium>`), wie in `survival_test.py`.
   - `check_stat(obj: str, minimum: int)`: liefert die Prüffunktion `(ok, detail)`.
   - `count_entities(selector: str) -> int`: `scoreboard objectives add lab_tmp dummy` (Fehler ignorieren), `execute store result score #n lab_tmp if entity <selector>`, `scoreboard players get #n lab_tmp`.
   - `count_cells(cells: list[tuple[int,int,int]], block: str) -> int`: zählt nicht destruktiv über `block_is()`. Blöcke dürfen Tags (`#minecraft:logs`) oder Zustände (`minecraft:wheat[age=7]`) sein.
   - `daytime() -> int`: `time query daytime`, Regex `(\d+)`.

**Schritt 1 · Gang-Planer (reine Logik, testbar)**
Datei `src/main/java/gg/kai/aibrain/bot/mining/StripminePlan.java`:
```java
public record StripminePlan(BlockPos start, Direction forward, int length, int wall, int branchLength) {
    /** Zellen auf Fußhöhe in Grabreihenfolge: Hauptgang-Abschnitt, dann linker und rechter Seitengang, dann weiter. */
    public List<BlockPos> footCells();
    /** Abzweige bei Hauptgang-Index i mit i % (wall + 1) == 0 und i > 0. */
    public List<Integer> branchIndices();
    /** Fackelpositionen: alle torchEvery Zellen an der linken Wand (Blickrichtung), Höhe Fuß+1. */
    public List<BlockPos> torchCells(int torchEvery);
}
```
- Der Hauptgang ist 1 breit und 2 hoch (Fuß- und Kopfzelle). Seitengänge gehen rechtwinklig nach links und rechts ab, sind `branchLength` lang und ebenfalls 1×2.
- Der Abstand zwischen Seitengängen ist `wall` Blöcke massive Wand, also Abzweig alle `wall + 1`. Default `wall = 5` (CURRICULUM: „effizient", ungerade bevorzugt). Erlaubt sind 2 bis 7.
- Die Treppe nach unten (`descentCells(fromY, toY)`) ist eine 1-breite Treppe in `forward`-Richtung, je Stufe 3 Zellen (vorn Kopf, vorn Fuß, vorn unter Fuß). Sie geht nie senkrecht nach unten.

**Schritt 2 · Sichtbarkeits-Scanner (fair play)**
Datei `bot/mining/ExposedOres.java`:
- `static List<BlockPos> exposed(Level level, Collection<BlockPos> openCells, Predicate<BlockState> ore)` liefert nur Erzblöcke, die an eine **vom Bot geöffnete oder natürlich offene** Zelle grenzen (6er-Nachbarschaft). Es gibt keinen Würfel-Scan durch Fels.
- Der Erzfilter ist eine Konfigliste `mining.ores` in `config/aibrain.json`. Default: alle Blöcke der Tags `#minecraft:coal_ores`, `#minecraft:iron_ores`, `#minecraft:copper_ores`, `#minecraft:gold_ores`, `#minecraft:redstone_ores`, `#minecraft:lapis_ores`, `#minecraft:diamond_ores`, `#minecraft:emerald_ores`.
- **Adern verfolgen:** Nach jedem abgebauten Erzblock gilt dessen Zelle als offen. Dadurch werden neue Nachbarn sichtbar (Flood-Fill nur über sichtbare Flächen, maximal 32 Blöcke je Ader). Ist ein Erzblock nicht in Reichweite (`bot.isWithinBlockInteractionRange(pos, 0.0)`), gräbt der Task eine Zelle Richtung Erz (zählt als `dug`).

**Schritt 3 · Makro-Skill `stripmine`**
Datei `bot/tasks/StripmineTask.java implements BotTask`, Tool in `agent/tools/MiningTools.java`.

Tool-Schema:
```json
{"name":"stripmine","parameters":{"type":"object","properties":{
  "y":{"type":"integer","description":"Fußhöhe der Gänge, Default -54 (Diamant)"},
  "length":{"type":"integer","description":"Länge des Hauptgangs, Default 32, max 128"},
  "wall":{"type":"integer","description":"Wandstärke zwischen Seitengängen, Default 5, 2..7"},
  "branch_length":{"type":"integer","description":"Länge je Seitengang, Default 16, max 32"},
  "direction":{"type":"string","description":"north|east|south|west|auto (auto = Blickrichtung)"},
  "torch_every":{"type":"integer","description":"Fackelabstand, Default 11 (10..12 laut S1)"},
  "return":{"type":"boolean","description":"am Ende zum Start zurück, Default true"},
  "max_minutes":{"type":"integer","description":"Zeitbudget, Default 15"}},
 "required":[],"additionalProperties":false}}
```

Ablauf je Tick (Zustandsautomat `DESCEND → MAIN → BRANCH_L → BRANCH_R → … → RETURN → DONE`):
1. **Vorbedingungen:** Prüfe vor dem Start, ob eine Spitzhacke im Inventar ist, die `deepslate` abbauen kann (`isCorrectToolForDrops`). Fehlt sie: `stopped:"no_pickaxe"`. Liegt `y ≤ 0` und es gibt keine Eisen- oder bessere Spitzhacke, kommt eine Warnung in `warnings` („Diamant braucht Eisenspitzhacke"). Fackeln: ≥ ⌈Gesamtlänge/`torch_every`⌉ + 4. Sonst versucht der Task einmal `craft minecraft:torch` über `CraftingHelper` aus Kohle/Holzkohle + Stöcken, sonst `stopped:"no_torches"`. Füllmaterial: ≥ 16 aus `#aibrain:filler` = cobblestone, cobbled_deepslate, dirt, netherrack, tuff, andesite, diorite, granite (Tag als Konstantenliste im Code).
2. **Abstieg:** Ist `|bot.y − y| > 0`, gräbt der Task die Zellen aus `descentCells` ab und läuft sie hinunter. Er gräbt nie den Block direkt unter den Füßen ohne Stufe davor.
3. **Pro zu grabender Zelle** (Fuß, dann Kopf) gelten diese Sicherheitsregeln, bevor der Block bricht:
   - **Lava:** Ist in einem der 6 Nachbarn der Zielzelle Lava (`FluidTags.LAVA`), wird zuerst Füllmaterial in jede Lava-Nachbarzelle gesetzt, die von einer Standzelle erreichbar ist (`PlaceBlockTask`, Lava ist ersetzbar). Lässt sich das nicht abdichten, wird der Seitengang als `blocked_lava` beendet. `lava_sealed++`.
   - **Wasser:** genauso, Zähler `water_sealed`.
   - **Fallende Blöcke:** Ist der Block über der geöffneten Zelle `FallingBlock`, wartet der Task 10 Ticks und bricht nach, bis die Zelle 3 Ticks stabil Luft ist (maximal 16 Wiederholungen, `gravel_waits++`). Der Bot steht dabei nie in der Fallzelle, sondern eine Zelle dahinter.
   - **Absturz:** Wäre unter der neuen Fußzelle Luft oder Höhle mit ≥ 3 Fallhöhe, setzt der Task zuerst Füllmaterial unter die Fußzelle.
4. Abbau über die vorhandene `MineBlockTask`. Drops sammelt der bestehende Ablauf ein.
5. **Fackeln:** an den Positionen aus `torchCells(torch_every)`. Gesetzt wird eine Wandfackel an der linken Wand auf Kopfhöhe. Ist die Wand Luft, kommt eine Bodenfackel. Auf dem Rückweg stehen die Fackeln damit rechts (S1).
6. **Höhlen:** Öffnet eine Grabung eine Zelle, die nicht im Plan steht, wird per Flood-Fill über Luft/`cave_air` gezählt (maximal 64). Bei > 20 Zellen ist es eine Höhle. Dann prüft der Task alle Höhlenzellen ≤ 5 Blöcke um die Öffnung mit `level.getBrightness(LightLayer.BLOCK, pos)`. Liegt eine bei 0, setzt er eine Fackel auf die nächste erreichbare feste Fläche in Richtung dieser Zelle, bis keine mehr bei 0 liegt (maximal 6 Fackeln je Höhle, `caves_lit++`). Danach mauert er die Öffnung mit Füllmaterial zu, damit keine Mobs in den Gang kommen (`seal_caves`, Default true).
7. **Erzadern:** Nach jeder Zelle gibt `ExposedOres.exposed(...)` die sichtbaren Erze zurück, die abgebaut werden. Fehlt das Werkzeug (`!canHarvest`), steht der Block in `skipped_ores` mit Grund.
8. **Inventar:** Sind < 2 freie Hauptslots übrig, werden Steinsorten bis auf 64 Füllblöcke weggeworfen (`drop`-Logik aus `CoreTools`). Ist danach nichts mehr frei: `stopped:"inventory_full"`.
9. **Werkzeug:** Hat die Spitzhacke < 10 Haltbarkeit übrig, wechselt der Task auf eine zweite. Sonst `stopped:"tool_worn"`, die Spitzhacke wird nicht kaputt gegraben.
10. **Rückweg:** Bei `return=true` läuft der Bot per `MoveToTask` in Abschnitten ≤ 100 Blöcke durch den Hauptgang und die Treppe zum Start.

Rückgabe:
```json
{"ok":true,"stopped":"done","y":-54,"direction":"east","main_length":32,"branches":10,
 "dug":398,"ores":{"minecraft:deepslate_diamond_ore":4,"minecraft:deepslate_redstone_ore":9},
 "gained":{"minecraft:diamond":4,"minecraft:redstone":38},"veins":5,"skipped_ores":[],
 "torches_placed":12,"lava_sealed":1,"water_sealed":0,"caves_lit":1,"gravel_waits":2,
 "ore_per_dug_block":0.033,"start":[100,-54,20],"end":[100,-54,20],"seconds":611,"warnings":[]}
```
`stopped` ∈ `done|no_pickaxe|no_torches|tool_worn|inventory_full|hostile|time|blocked`.

**Schritt 4 · Makro-Skill `tree_farm`**
Dateien `bot/tasks/TreeFarmTask.java`, `bot/mining/TreeFeller.java`, Tool in `MiningTools`.
```json
{"name":"tree_farm","parameters":{"type":"object","properties":{
  "action":{"type":"string","description":"plant|harvest|cycle (harvest + replant)"},
  "x1":{"type":"integer"},"z1":{"type":"integer"},"x2":{"type":"integer"},"z2":{"type":"integer"},
  "sapling":{"type":"string","description":"z. B. minecraft:oak_sapling, Default: häufigster Setzling im Inventar"},
  "spacing":{"type":"integer","description":"Abstand zwischen Setzlingen, Default 3"},
  "bonemeal":{"type":"boolean","description":"Knochenmehl auf Setzlinge, Default false"}},
 "required":["action","x1","z1","x2","z2"],"additionalProperties":false}}
```
- **plant:** Raster im Rechteck mit Abstand `spacing`. Gepflanzt wird nur auf `#minecraft:dirt`, und nur wenn darüber 6 Zellen Luft sind und Licht ≥ 9 herrscht (S2). Andernfalls kommt eine Fackel daneben, falls vorhanden. Pflanzen geht über `use_item` auf die Oberseite (siehe CMP-8, Schritt 1, oder `PlaceBlockTask` mit dem Setzling-Item). Bei 2×2-Arten (dark_oak, Riesenfichte, Dschungel) werden 4 Setzlinge im Quadrat gesetzt.
- **harvest:** `TreeFeller.collect(level, base)` sammelt alle `#minecraft:logs` per 26er-Nachbarschaft ab dem Stamm, maximal 96. Es zählen nur Stämme, an denen Blätter mit `persistent=false` hängen. Das schützt Holzhäuser (KNOWN_ISSUES #23). Liegen Stämme außer Reichweite (über Augenhöhe + 4,5), baut der Bot sich eine Säule aus Füllmaterial unter sich und trägt sie danach wieder ab. Gefällt wird von unten nach oben. Danach werden Setzlinge und Äpfel im Radius 6 eingesammelt (`CollectItemsTask`, 15 s warten, damit Blätter zerfallen).
- **Nachpflanzen:** auf denselben Grundblock. Ist er Gras oder Erde, steht danach dort wieder ein Setzling.

Rückgabe:
```json
{"ok":true,"action":"cycle","trees_felled":4,"logs":{"minecraft:oak_log":23},"saplings_planted":4,
 "saplings_gained":7,"floating_logs_left":0,"skipped":[{"pos":[3,64,9],"reason":"player_build"}]}
```

**Schritt 5 · Prompt-Hinweis**
In `AgentController.systemPrompt()` stehen zwei Sätze: „For ores call stripmine once instead of mine_nearest; never dig straight down." und „For wood farms call tree_farm with action=cycle."

## Akzeptanzkriterien
- [ ] AC1 **Parcours** (`stripmine-parcours`, Definition unten): Alle 7 gesetzten Diamant-Erzzellen sind danach Luft (`count_cells(..., "minecraft:air") + count_cells(..., "minecraft:cave_air") == 7`). `minecraft:diamond` ist um ≥ 7 gestiegen (`check_gained`), und `stat_get("lab_dia") ≥ 7` (Kriterium `minecraft.mined:minecraft.deepslate_diamond_ore`).
- [ ] AC2 Keine geplante Gangzelle (Python-Port des Plans) enthält Lava (`block_is(..., "minecraft:lava") == False` für alle). Der Bot lebt (`check_alive`).
- [ ] AC3 Licht: ≥ 95 % der geplanten Fußzellen haben Blocklicht ≥ 1. Probe je Zelle: `execute positioned x y z if predicate {condition:"minecraft:location_check",predicate:{light:{light:{min:1}}}}` (?). Fallback, falls die Inline-Form in 26.3 nicht geht: Fackel-Anzahl im Gang ≥ ⌈Ganglänge/12⌉ über `count_cells` mit `#minecraft:wall_torches`-Zellen der linken Wand (?).
- [ ] AC4 Die 8 Zellen der Höhlen-Attrappe innerhalb von 3 Blöcken zur Öffnung haben Licht ≥ 1 (gleiche Probe), oder die Öffnung ist mit `#aibrain:filler`-Material verschlossen *und* das Licht ist ≥ 1 auf der Gangseite.
- [ ] AC5 Kein senkrechter Schacht: Zwischen Start-Oberfläche und Y −54 gibt es in der Säule über dem Startpunkt keine 3 übereinanderliegenden offenen Zellen (Treppe statt Schacht), geprüft mit `block_open()`.
- [ ] AC6 **Natur** (`stripmine-natural`, 3 Läufe, feste Startposition): Mittelwert von „Erzblöcke pro gegrabenem Block" (`stat`-Summe aller `minecraft.mined:*_ore`-Objectives / Zahl der geplanten Zellen, die Luft sind) ≥ 1,5 × der Baseline `freedig-baseline` auf derselben Welt (?: Faktor nach dem ersten Baseline-Lauf festlegen).
- [ ] AC7 **Baumfarm** (`tree-farm-cycle`): In den 4 Stammsäulen (je 0..10 über Grund) gibt es keinen `#minecraft:logs`-Block mehr. Auf allen 4 Grundzellen steht `#minecraft:saplings`, und `oak_log` ist um ≥ 12 gestiegen.
- [ ] AC8 Ein vom Setup gebautes Holzhaus (4 `oak_log`-Säulen ohne Blätter) neben der Farm steht unverändert (`count_cells == 4`).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/mining/StripminePlanTest.java` (Abzweigindizes bei `wall` 2–7, keine doppelten Zellen, Fackeln nur links, Treppe nie zwei Zellen senkrecht übereinander). `ExposedOresTest.java` mit Fake-Welt nach dem Muster von `NavigatorTest`: Ein Erz hinter 1 Block Fels gilt nicht als sichtbar, eine Ader von 3 Blöcken wird komplett gefunden. `TreeFellerTest.java`: Stamm ohne Blätter bleibt stehen, 2×2-Stamm wird ganz erfasst.
- **Live ohne LLM:** `/aibrain tool stripmine {"y":-54,"length":24,"wall":5,"branch_length":8,"direction":"east"}`, danach `aibrain status` bis `Last OK`, dann die Checks per RCON.
- **Labor-Szenarien** (in `SCENARIOS` ergänzen):
```python
{"id": "stripmine-parcours", "title": "Stripmining-Parcours Y -54",
 "goal": "Gang mit Wand 5, Adern ganz, Lava dicht, Höhle hell.",
 "task": "Call stripmine once with y=-54 length=24 wall=5 branch_length=8 direction=east return=true, "
         "then report the result JSON.",
 "setup": ["execute at AIBrain positioned ~ -54 ~ run fill ~-3 ~-4 ~-12 ~28 ~4 ~12 minecraft:deepslate",
           # Diamant-Ader: 3 sichtbar an Seitengang 1 links, 4 dahinter (nur per Aderverfolgung)
           "execute at AIBrain positioned ~ -54 ~ run fill ~6 ~ ~-3 ~6 ~1 ~-3 minecraft:deepslate_diamond_ore",
           "execute at AIBrain positioned ~ -54 ~ run setblock ~7 ~ ~-3 minecraft:deepslate_diamond_ore",
           "execute at AIBrain positioned ~ -54 ~ run fill ~6 ~ ~-4 ~7 ~1 ~-4 minecraft:deepslate_diamond_ore",
           "execute at AIBrain positioned ~ -54 ~ run setblock ~13 ~ ~2 minecraft:lava",       # Lava neben Gang 2 rechts
           "execute at AIBrain positioned ~ -54 ~ run fill ~18 ~2 ~0 ~18 ~4 ~0 minecraft:gravel",  # Kies über Hauptgang
           "execute at AIBrain positioned ~ -54 ~ run fill ~22 ~-1 ~-6 ~26 ~2 ~-4 minecraft:cave_air", # Höhle
           "execute at AIBrain positioned ~ -54 ~ run fill ~ ~ ~ ~ ~1 ~ minecraft:air",
           "execute at AIBrain run tp AIBrain ~ -54 ~",
           "scoreboard objectives remove lab_dia",
           "scoreboard objectives add lab_dia minecraft.mined:minecraft.deepslate_diamond_ore"],
 "start_inventory": {"minecraft:iron_pickaxe": 2, "minecraft:torch": 32, "minecraft:cobblestone": 64,
                     "minecraft:bread": 8},
 "checks": [("alive", check_alive()), ("veins", check_stripmine_ores()), ("no_lava", check_tunnel_no_lava()),
            ("light", check_tunnel_light()), ("cave", check_cave_lit()), ("dia_stat", check_stat("lab_dia", 7))],
 "timeout": 1500}
```
  `check_stripmine_ores`, `check_tunnel_no_lava`, `check_tunnel_light` und `check_cave_lit` lesen `_START_POS` und rechnen die Zellen mit `stripmine_cells(start, "east", 24, 5, 8)` nach, einem Python-Port von `StripminePlan.footCells()`. Ein gemeinsamer JSON-Testvektor in `scripts/test_stripmine_plan.py` sichert ab, dass Java und Python dieselben Zellen liefern. Die genauen Offsets der Erze müssen beim Umsetzen gegen den echten Plan geprüft werden (?).
  `stripmine-natural`: kein Setup außer `tp` auf eine feste Koordinate in der Labor-Welt (P1-5 Seed), Start-Inventar wie oben, Stat-Objectives für alle 8 Erzsorten. `freedig-baseline`: dieselbe Position, Task „Mine as many ores as you can in 10 minutes without using stripmine". `stripmine` wird für diesen Lauf in der Config ausgeblendet (`tools.disabled` (?)).
  `tree-farm-cycle`: Setup `fill` einer 11×11-Grasfläche, `place feature minecraft:oak ~2 ~ ~2` (sowie ~2/~6, ~6/~2, ~6/~6), 4 `oak_log`-Säulen ohne Blätter als „Haus" bei ~9; Start-Inventar `stone_axe`, 16 `dirt`. Checks wie AC7/AC8.
- **Regression:** `scripts/survival_test.py` bleibt 7/7.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Deterministischer Makro-Skill `stripmine`, Erz nur über sichtbare Flächen | Ein LLM-Aufruf statt hunderter, reproduzierbar, fair (kein X-Ray), messbar | Viel Java-Code; Ertrag etwas geringer als mit X-Ray | Standard für S2 |
| B LLM plant Gang Block für Block mit `mine_block` | Kein neuer Code | Hunderte Schritte, teuer (Token), gräbt erfahrungsgemäß senkrecht (KI #2) | Nie für Serienarbeit |
| C Makro-Skill mit `BlockScan` durch Fels (X-Ray) | Mehr Erz pro Block | Verstößt gegen „spielt wie ein Mensch", auf fremden Servern Anti-Cheat-Risiko | Nur als bewusst gewählte Option `mining.xray=true` (Entscheidung Projektinhaber) |
| D Höhlen erkunden statt graben | Schneller laut S2 | Gefährlich, schwer deterministisch zu prüfen | Später eigener Skill `cave_explore` |

**Was wäre, wenn …**
- … die Gangzelle an eine große Lavasee-Fläche grenzt (Y −55 bis −63 ist Lava häufig) → nur Lava-Nachbarn dichten, die eine Standzelle erreicht. Gelingt das nicht, wird der Seitengang mit `blocked_lava` beendet. Ist der Hauptgang blockiert, versetzt sich der Task um `wall + 1` seitlich und gräbt parallel weiter. Bei drei Blockaden in Folge: `stopped:"blocked"`.
- … der Bot beim Abstieg in eine Höhle durchbricht → Absturzregel (Füllblock unter die Fußzelle), Höhle ausleuchten, Treppe neben der Höhle fortsetzen.
- … ein Creeper oder Zombie in den Gang kommt → TOK-3 pausiert den Task und wehrt ab. Ohne TOK-3 kommt `stopped:"hostile"` mit Position, das LLM entscheidet (`attack`, dann `stripmine` erneut, setzt am Ende fort, weil gegrabene Zellen übersprungen werden).
- … die Fackeln ausgehen → einmal aus Kohle craften (Kohle fällt beim Graben an). Sonst `stopped:"no_torches"`, nie im Dunkeln weitergraben.
- … der Baum ein Riesenbaum (Fichte 2×2, > 20 hoch) ist → Säule bis maximal 24 Blöcke. Darüber kommt `skipped: tall_tree`, damit keine schwebende Krone über 24 zurückbleibt; der Baum bleibt dann ganz stehen.
- … die Welt auf einem fremden Server Anti-X-Ray (Fake-Erze) nutzt → irrelevant, weil nur sichtbare Erze zählen. Ein Fake-Erz, das nach dem Abbau Stein droppt, steht in `warnings`.

## Risiken und offene Fragen
- Inline-Predicate `location_check` mit `light` in `execute if predicate` (?). Sonst gibt es ein kleines Labor-Datapack.
- Ertragsziel AC6 ist relativ zu einer noch nicht gemessenen Baseline (?).
- Pfad-Abschnitte ≤ 128 (`Navigator.MAX_RANGE`) beim Rückweg langer Gänge: Ein Gang ≤ 128 passt.
- Offene Entscheidung: Ist X-Ray (Option C) jemals erlaubt, z. B. auf eigenen Servern?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
