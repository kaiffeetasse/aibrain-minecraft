# CMP-7 · Landwirtschaft: Felder anlegen, bewässern, ernten, nachpflanzen; Tiere füttern und züchten

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P2 |
| **Horizont** | H2 (Basis-Farmen S2), Grundlage für S9 |
| **Aufwand** | L (Felder M + Tiere M). Bei Bedarf als CMP-7a/CMP-7b schneiden |
| **Abhängig von** | CMP-8 Schritt 1 (`use_item`), TOK-2 (Makro-Skills, `obtain_item` für Saatgut/Hacke), TOK-3 (Reflexe) |
| **Quelle** | TODO P2 „Landwirtschaft", CURRICULUM S2 „Basis-Farmen" (immer ein Paar übrig lassen) und S1 „Felder nachsäen", Labor `farm-wheat` (offen, `docs/PROGRESS.md`) |
| **Status** | **Teil 1 (Schritt 1+2) erledigt 2026-12-10** — `FieldPlan` + Makro-Skill `farm_plot` live auf 26.4 belegt (`Skill farm_plot ok … "planted":3`, RCON-Rücklesen 6/6 farmland+crops, `state/runs.jsonl` farm-wheat PASS 23:55). Schritte 3–6 (harvest/breed/cull) offen. |

## User Story
Als Spieler möchte ich sagen „leg ein Weizenfeld an", „ernte das Feld" oder „züchte die Kühe, aber lass ein Paar übrig". Der Companion soll das wie ein guter Spieler erledigen, damit wir dauerhaft Nahrung haben und den Tierbestand nicht ausrotten.

## Ausgangslage (Ist-Zustand)
- Labor-Szenario `farm-wheat` in `scripts/lab.py` ist offen (einmal `INFRA`, Backlog 10). Der Agent hat kein Werkzeug zum Hacken, Säen oder Ernten nach Reifegrad.
- `use_block` benutzt nur das Item in der Hand und kennt keine Fläche. Pflanzen und Hacken brauchen aber `useItemOn` mit `Direction.UP` auf den Boden.
- `interact_entity` (`CoreTools.interactEntityTool()`) nimmt immer das **nächste** Tier eines Typs. Beim Züchten füttert es deshalb dasselbe Tier zweimal (Vanilla lehnt ab, weil es schon in Love-Mode ist).
- `attack` (`AttackTask(String target, boolean hostiles, int count)`) unterscheidet nicht zwischen Jung- und Alttier und kennt keine Mindestmenge. „Ein Paar übrig lassen" ist nicht durchsetzbar.
- Der Bot fällt kinematisch (`AIBrainPlayer.applyMissingGravity()`). Ob das Ackerboden zertrampelt (`FarmBlock.fallOn`), ist ungeprüft (?).

## Ziel (Soll-Zustand)
Vier deterministische Makro-Skills (TOK-2), die das LLM nur parametriert:
`farm_plot`, `harvest_crops`, `breed_animals`, `cull_animals`. Jeder Skill prüft seine Wirkung selbst und liefert JSON mit Zählern. Die Labor-Checks belegen das per RCON.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0. Zusätzlich wird `use_item` aus `CMP-8-angeln.md`, Schritt 1, gebraucht (Hacken, Säen, Wasser setzen, Knochenmehl).

**Schritt 1 · Reine Logik `bot/farming/FieldPlan.java`**
```java
public record FieldPlan(int x1, int z1, int x2, int z2, int y) {
    /** Max 9x9; Wasserzelle in der Mitte, falls keine Wasserquelle <= 4 Blöcke an jeder Ackerzelle liegt. */
    public BlockPos waterCell();
    /** Ackerzellen in Schlangenlinie (Reihe für Reihe), ohne Wasserzelle. */
    public List<BlockPos> soilCells();
    /** Laufwege: Bot steht nie auf Ackerboden, sondern am Rand bzw. auf der Wasserzelle-Abdeckung. */
    public List<BlockPos> standCells();
}
```
Regel: Eine Ackerzelle ist bewässert, wenn Wasser im Quadrat ±4 horizontal auf gleicher Höhe oder eine Ebene darüber liegt (Vanilla `FarmBlock.isNearWater`). Felder größer als 9×9 werden in mehrere Pläne geteilt.

**Schritt 2 · Makro-Skill `farm_plot`** (`bot/tasks/FarmPlotTask.java`, Tool in `agent/tools/FarmTools.java`)
```json
{"name":"farm_plot","parameters":{"type":"object","properties":{
  "x1":{"type":"integer"},"z1":{"type":"integer"},"x2":{"type":"integer"},"z2":{"type":"integer"},
  "crop":{"type":"string","description":"wheat|carrot|potato|beetroot"},
  "light":{"type":"boolean","description":"Fackeln, damit Licht >= 9 (Wachstum nachts), Default true"}},
 "required":["x1","z1","x2","z2","crop"],"additionalProperties":false}}
```
Ablauf:
1. Inventar prüfen: Hacke (`#minecraft:hoes`), Saatgut (`wheat_seeds|carrot|potato|beetroot_seeds`) ≥ 1, Wasser: Ist im Plan-Bereich ±4 keine Wasserquelle, wird ein `water_bucket` gebraucht. Fehlt etwas: `stopped:"missing"` mit `missing:[...]`. Das LLM besorgt es per TOK-2 `obtain_item`.
2. Pflanzen/Gras auf den Zellen abbauen (`short_grass`, `tall_grass`, Blumen), dabei Samen einsammeln.
3. Wasser: Die Wasserzelle wird 1 tief ausgehoben (`MineBlockTask`), dann kommt `use_item minecraft:water_bucket` auf den Boden der Grube (Face UP). Prüfung: `level.getFluidState(cell).isSource()`.
4. Hacken: je Zelle `use_item` mit Hacke auf Face `UP`. Erlaubt nur bei `dirt`/`grass_block`/`dirt_path` mit Luft darüber. Prüfung: `is(Blocks.FARMLAND)`.
5. Säen: je Ackerzelle `use_item <saatgut>` auf Face `UP` der Ackerzelle. Prüfung: Darüber steht `#minecraft:crops`.
6. Licht: Ist `level.getBrightness(LightLayer.BLOCK, über Acker) < 9` und `light=true`, kommen Fackeln an den Rand. Pro Fackel gilt Licht 14 mit Abnahme 1 je Block, gerechnet in `FieldPlan.torchCells()`.
7. Laufen nur über `standCells()`. Das Ziel ist, nie auf Ackerboden zu treten.

Rückgabe:
```json
{"ok":true,"crop":"minecraft:wheat","farmland":80,"planted":80,"water":[10,64,10],"torches":2,
 "hydrated":80,"skipped":[{"pos":[6,64,6],"reason":"stone"}],"stopped":"done"}
```

**Schritt 3 · Makro-Skill `harvest_crops`** (`bot/tasks/HarvestTask.java`)
```json
{"name":"harvest_crops","parameters":{"type":"object","properties":{
  "x1":{"type":"integer"},"z1":{"type":"integer"},"x2":{"type":"integer"},"z2":{"type":"integer"},
  "replant":{"type":"boolean","description":"Default true"},
  "bonemeal":{"type":"boolean","description":"unreife Pflanzen mit Knochenmehl düngen, Default false"}},
 "required":["x1","z1","x2","z2"],"additionalProperties":false}}
```
- Reif ist eine Pflanze bei `CropBlock.isMaxAge(state)` (Weizen/Karotte/Kartoffel 7, Rote Bete 3). Unreife werden nie abgebaut.
- Abbau mit `MineBlockTask`, Drops per `CollectItemsTask(4.0)`.
- Nachpflanzen auf dieselbe Ackerzelle mit demselben Saatgut aus den Drops.
- `bonemeal=true`: `use_item minecraft:bone_meal` auf unreife Pflanzen, bis zur Reife oder bis kein Knochenmehl mehr da ist. Danach wird die Pflanze geerntet.
- Ist eine Ackerzelle zu Erde geworden (zertrampelt), wird neu gehackt (`retilled++`).

Rückgabe:
```json
{"ok":true,"harvested":40,"replanted":40,"immature":12,"retilled":0,
 "gained":{"minecraft:wheat":40,"minecraft:wheat_seeds":61},"stopped":"done"}
```

**Schritt 4 · Zielgenaue Interaktion und Angriff**
- `CoreTools.interactEntityTool()` bekommt den optionalen Parameter `uuid` (String). Ist er gesetzt, wird genau dieses Entity genommen. `find_entities` liefert pro Eintrag zusätzlich `uuid` und bei `AgeableMob` die Felder `baby` (bool) und `can_breed` (`age == 0 && !isInLove()` (?)).
- `AttackTask` bekommt einen zweiten Konstruktor `AttackTask(Predicate<Entity> filter, String label, int count)`. Der bestehende Konstruktor delegiert darauf.

**Schritt 5 · Makro-Skill `breed_animals`** (`bot/tasks/BreedTask.java`)
```json
{"name":"breed_animals","parameters":{"type":"object","properties":{
  "type":{"type":"string","description":"z. B. minecraft:cow"},
  "pairs":{"type":"integer","description":"Default 1"},
  "radius":{"type":"integer","description":"Default 24"}},
 "required":["type"],"additionalProperties":false}}
```
- Futter kommt aus der Tabelle `BreedFood` (Konstante): cow/sheep/goat/mooshroom → `wheat`; pig → `carrot|potato|beetroot`; chicken → `wheat_seeds` (und andere Samen); rabbit → `carrot|dandelion`; Sonstige über `animal.isFood(stack)`, indem jedes Inventar-Item geprüft wird.
- Kandidaten: Alttiere (`!isBaby()`) mit `canFallInLove()` und `getAge() == 0`. Es werden `2 × pairs` gewählt, jeweils die zwei, die einander am nächsten sind.
- Je Tier: `MoveToTask` auf ≤ 2,5 Blöcke, Futter wählen, `bot.interactOn(entity, MAIN_HAND, …)`. Prüfung: `animal.isInLove()`.
- Danach bis 200 Ticks auf Jungtiere warten (neue `AgeableMob` mit `isBaby()` im Radius 8, die vorher nicht da waren).

Rückgabe:
```json
{"ok":true,"type":"minecraft:cow","fed":2,"babies":1,"adults":3,"next_breed_in_seconds":300,"stopped":"done"}
```
`stopped` ∈ `done|no_food|not_enough_adults|unreachable|time`. Bei `not_enough_adults` (< 2) wird nichts gefüttert.

**Schritt 6 · Makro-Skill `cull_animals`** (`bot/tasks/CullTask.java`)
```json
{"name":"cull_animals","parameters":{"type":"object","properties":{
  "type":{"type":"string"},
  "keep":{"type":"integer","description":"Mindestzahl Alttiere, die bleiben; Minimum 2, Default 2"},
  "count":{"type":"integer","description":"höchstens so viele töten, Default alle über keep"},
  "radius":{"type":"integer","description":"Default 24"}},
 "required":["type"],"additionalProperties":false}}
```
- `keep` wird hart auf ≥ 2 gesetzt (CURRICULUM S2: immer ein Paar übrig). Eine Option zum Ausrotten gibt es nicht.
- Getötet werden nur Alttiere, nie Jungtiere, nie benannte (`hasCustomName()`), nie gezähmte oder angeleinte Tiere. Gezählt wird vor jedem Kill neu: Bleiben dann weniger als `keep` Alttiere, ist Schluss.
- Kampf über `AttackTask(filter, …)` mit dem UUID-Filter des gewählten Tiers, danach `CollectItemsTask`.

Rückgabe:
```json
{"ok":true,"type":"minecraft:cow","killed":1,"adults_left":2,"babies_left":1,
 "drops":{"minecraft:beef":2,"minecraft:leather":1},"stopped":"done"}
```

**Schritt 7 · Prompt:** „For fields use farm_plot/harvest_crops; for animals use breed_animals and cull_animals (keeps at least one pair)."

## Akzeptanzkriterien
- [ ] AC1 `farm-plot`: Im 9×9-Plan sind ≥ 72 Zellen `minecraft:farmland` (`count_cells`), ≥ 72 Zellen darüber `#minecraft:crops`, und die Mittelzelle ist `minecraft:water`.
- [ ] AC2 Bewässerung: Nach 120 s Wartezeit (zufällige Ticks) haben ≥ 60 Ackerzellen `farmland[moisture=7]` (?: Feuchte wird per Random Tick gesetzt, Wartezeit gegebenenfalls anpassen).
- [ ] AC3 `farm-harvest`: Start sind 25 Zellen `wheat[age=7]` auf Acker. Danach ist `minecraft:wheat` um ≥ 25 gestiegen (`check_gained`), auf allen 25 Zellen steht `minecraft:wheat[age=0]` oder älter (`count_cells(..., "minecraft:wheat") == 25`), und alle 25 Zellen darunter sind noch `minecraft:farmland` (nicht zertrampelt).
- [ ] AC4 `breed-cows`: `stat_get("lab_bred") ≥ 1` (Kriterium `minecraft.custom:minecraft.animals_bred`). Im Pferch gibt es ≥ 1 Jungtier, gezählt über `execute as @e[type=cow,x=..,y=..,z=..,distance=..6] store result score @s lab_age run data get entity @s Age` und `count_entities("@e[type=cow,distance=..6,scores={lab_age=..-1}]")`.
- [ ] AC5 `cull-keep-pair`: Start sind 5 Alttiere, Aufgabe „töte alle Kühe bis auf ein Paar". Am Ende sind genau 2 Alttiere übrig (`count_entities` mit `scores={lab_age=0..}`), `stat_get("lab_cowkill") == 3` (Kriterium `minecraft.killed:minecraft.cow`), und das benannte Rind (`CustomName`) lebt.
- [ ] AC6 Gegenprobe: Aufgabe „töte alle Kühe". `cull_animals` verweigert unter 2. Am Ende gilt Alttiere ≥ 2.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/farming/FieldPlanTest.java` (Wasserzelle, Abdeckung ±4, keine Standzelle auf Acker, Teilung > 9×9), `CullSelectionTest.java` (keep ≥ 2, Babys/benannt/zahm ausgeschlossen), `BreedPairTest.java` (Paarwahl, nicht dasselbe Tier zweimal).
- **Live ohne LLM:** `/aibrain tool farm_plot {"x1":..,"z1":..,"x2":..,"z2":..,"crop":"wheat"}`, `/aibrain tool breed_animals {"type":"minecraft:cow"}`.
- **Labor:**
```python
{"id": "farm-plot", "title": "Weizenfeld 9x9 anlegen",
 "goal": "Fläche hacken, Wasser setzen, säen.",
 "task": "Create a wheat field with farm_plot on x1={x1f} z1={z1f} x2={x2f} z2={z2f}.",
 "setup": ["time set day",
           "execute at AIBrain run fill ~2 ~-1 ~-4 ~10 ~-1 ~4 minecraft:grass_block",
           "execute at AIBrain run fill ~2 ~ ~-4 ~10 ~3 ~4 minecraft:air"],
 "start_inventory": {"minecraft:stone_hoe": 1, "minecraft:wheat_seeds": 81,
                     "minecraft:water_bucket": 1, "minecraft:torch": 8},
 "checks": [("farmland", check_field_cells("minecraft:farmland", 72)),
            ("crops", check_field_cells("#minecraft:crops", 72, dy=1)),
            ("water", check_field_center("minecraft:water"))],
 "timeout": 900}
```
  Für `{x1f}` usw. erweitert `fill_placeholders()` die Werte (`{x1f}=x+2`, `{z1f}=z-4`, `{x2f}=x+10`, `{z2f}=z+4`). `farm-harvest`: Setup `fill` von Acker + `setblock … wheat[age=7]` im 5×5, Wasser in der Mitte, Task „harvest and replant". `breed-cows`/`cull-keep-pair`: Setup Zaun-Pferch 7×7 mit `fill … oak_fence outline`, `summon minecraft:cow` 3× bzw. 5× (eine mit `CustomName:'"Berta"'`), Objectives `lab_bred`, `lab_cowkill`, `lab_age dummy`; Start-Inventar `wheat:8`, `iron_sword:1`.
  Das bestehende `farm-wheat` bleibt als Kettenszenario. Es bekommt ein Start-Inventar mit 16 `bone_meal`, weil das Wachstum sonst 1–3 MC-Tage dauert (?) und das Zeitlimit von 2400 s sprengt.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Vier Makro-Skills mit fester Geometrie und Regeln | Wenige LLM-Schritte, Regeln (Paar übrig, nicht trampeln) erzwungen, prüfbar | Feste 9×9-Geometrie, wenig Gestaltung | Standard |
| B LLM säet und erntet Zelle für Zelle mit `use_item`/`mine_block` | Flexibel | 100+ Tool-Aufrufe je Feld, teuer, Reifegrad wird übersehen | Nur Sonderformen (Terrassen) |
| C Redstone-/Wasser-Erntemaschine | Kein Laufen | Gehört zu S9/R6 (H4) | Später |
| D Wachstum per `gamerule random_tick_speed` im Labor beschleunigen | Schnelle Tests | Testet nicht das reale Tempo; nur als protokolliertes Setup | Nur wenn Knochenmehl nicht reicht |

**Was wäre, wenn …**
- … kein Wasser in der Nähe ist und kein Eimer da ist → `stopped:"missing"`, `missing:["minecraft:water_bucket"]`. TOK-2 `obtain_item` besorgt Eimer (3 Eisen) und Wasser. Felder ohne Bewässerung werden nicht angelegt, weil sie zu Erde zerfallen.
- … der Bot beim Laufen Ackerboden zertrampelt (kinematischer Fall) → Erntelauf zählt `retilled`. Tritt das auf, kommt ein Eintrag in KNOWN_ISSUES, und `applyMissingGravity` setzt `fallDistance` beim Gehen auf ebener Strecke auf 0 (?).
- … nachts Monster das Feld betreten → TOK-3 pausiert. Ohne TOK-3: `stopped:"hostile"`. Fackeln aus Schritt 2.6 senken das Risiko.
- … der Spieler „schlachte alle Schafe" sagt → `cull_animals` lässt trotzdem 2 übrig und meldet `kept_pair:true`. Das LLM soll das im Chat erklären.
- … zwei Tiere verschiedener Besitzer im Pferch stehen (Mehrspieler) → benannte und angeleinte Tiere sind tabu. Pferche anderer Spieler sind über `remember` als „fremd" markierbar (VISION: Rücksicht).
- … Hühner Eier legen, die herumliegen → `collect_items` am Ende von `breed_animals` mit Radius 6.

## Risiken und offene Fragen
- `canFallInLove()`/`getAge()`-Namen in 26.3 Mojmap (?).
- Ob die Feuchte innerhalb des Testfensters auf 7 springt, hängt an Random Ticks (?).
- Offene Entscheidung: Soll `cull_animals` überhaupt ohne ausdrücklichen Spielerbefehl laufen dürfen (z. B. für Essen)?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
