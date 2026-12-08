# TOK-2 · Deterministische Makro-Skills ohne LLM: `gather_wood`, `mine_resource`, `obtain_item`

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P0 |
| **Horizont** | H2 (VISION §2 „Techniken als fertige Muster, die das LLM nur parametriert") |
| **Aufwand** | L (3–5 Tage): M für `gather_wood`/`mine_resource`, M für Rezeptplaner und `obtain_item` |
| **Abhängig von** | TOK-1 (Messung, Benchmark B1–B3, B5, B6, B8). Wird ergänzt durch TOK-3 (Unterbrechung bei Gefahr). CMP-5 baut `stripmine`/`tree_farm` auf diesem Rahmen auf und nutzt `TreeFeller` aus dieser Story |
| **Quelle** | Auftrag des Projektinhabers („Holz finden und fällen komplett deterministisch"); VISION §2 (Gewohnheiten/Techniken), §5; vorhandene Keime `EnsureItemTask`, `MineNearestTask`, `CraftingHelper` |
| **Status** | **in Arbeit (2026-12-08)** — Skills und Planer laufen live, AC2–AC7 belegt mit kleinen n; **AC8 für hohe Stämme mit Füllmaterial belegt** (`tall-tree` 3/3, Weltprobe 0 Stämme); offen: hohe Stämme ohne Füllmaterial im Laubdach, 10er-Läufe je Aufgabe |

## User Story
Als Spieler möchte ich „hol 10 Holz" oder „mach dir eine Steinspitzhacke" sagen, und der Bot
erledigt das zuverlässig, ohne dass bei der Ausführung ein Sprachmodell nachdenken muss. So kostet
eine einfache Aufgabe kaum Tokens und gelingt jedes Mal gleich.

## Ausgangslage (Ist-Zustand)
- Das LLM setzt einfache Aufgaben aus vielen kleinen Tool-Aufrufen zusammen (`scan_blocks`,
  `move_to`, `mine_nearest`, `craft`, `inventory`). Jeder Aufruf ist ein voller LLM-Schritt
  (siehe TOK-1). Belegt sind zum Beispiel 112 Schritte für `torch-light` (`state/runs.jsonl`,
  2026-12-06 20:02) und das planlose Wandern vor dem ersten Craft (Backlog 2).
- Keime für Makros existieren schon:
  - `bot/tasks/MineNearestTask.java` baut N Blöcke eines Typs ab, den nächsten zuerst
    (`BlockScan.nearest`, Radius ≤ 48). Er bricht ab, wenn das Werkzeug fehlt
    (`canHarvest`), und erweitert den Radius nicht. Bäume behandelt er nur als einzelne Stämme
    und lässt Kronen schweben.
  - `bot/tasks/EnsureItemTask.java` (Tool `ensure_item`) hat Quellen aus einer festen Tabelle
    (`sourceBlockFor`, `mobFor`). Rezepte kennt er **nicht**: `wooden_pickaxe` liefert
    `no known source`.
  - `bot/CraftingHelper.craft(bot, item, count)` craftet über den `RecipeManager`, stellt einen
    Werkbank-Block aus dem Inventar auf (`chooseTableSpot`) und prüft Platz vor dem Verbrauch.
    Was fehlt: eine Rückwärtsauflösung „was brauche ich insgesamt?".
- Es gibt keinen Befehl, der ein Tool ohne LLM ausführt. Nur `/aibrain mine`, `goto`, `craft`
  und `attack` existieren als Einzelbefehle (`command/BotCommands.java`). CMP-5 Schritt 4 definiert
  `/aibrain tool <name> <json>`. Diese Story setzt ihn um, falls CMP-5 noch nicht so weit ist.

## Ziel (Soll-Zustand)
- Drei Makro-Skills (plus `follow_player` als kleiner Zusatz) laufen als deterministische
  `BotTask`s. Sie sind als LLM-Tools **und** über `/aibrain tool` ohne LLM aufrufbar.
- `obtain_item(item, n)` löst rekursiv auf: Inventar → Rezeptbaum aus dem `RecipeManager` →
  Werkzeug-Voraussetzungen → Abbau-Quelle → Ausführung in der richtigen Reihenfolge.
- Jeder Skill prüft sein Ergebnis selbst am Inventar (vorher/nachher). Er meldet nie mehr, als
  gezählt wurde.
- Alle Skills sind **zielbasiert und unterbrechbar** (Zielwert: absolute Inventar-Menge). Das
  braucht TOK-3, um nach einem Kampf weiterzumachen.

## Umsetzung
1. **Rahmen** (abgestimmt mit CMP-5 Schritt 1–5):
   - Paket `gg.kai.aibrain.skill` (neu) für Planer und Hilfsklassen. Tasks liegen in
     `gg.kai.aibrain.bot.tasks`, Tools in `agent/tools/SkillTools.java` mit
     `public static void register(ToolRegistry registry)`, registriert im `static`-Block von
     `AgentController`.
   - `BotTask` bekommt zwei Default-Methoden (für TOK-3, hier nur deklariert):
     `default void onPause(AIBrainPlayer bot) {}` und `default void onResume(AIBrainPlayer bot) {}`.
     Makro-Tasks implementieren `onResume`, indem sie Pfad und Ziel neu bestimmen.
   - Ergebnis-Konvention für alle Skills (JSON, Zahlen als Zahlen, Item-IDs voll qualifiziert):
     ```json
     {"ok":true,"skill":"gather_wood","wanted":10,"have_before":0,"have_after":11,"gained":11,
      "items":{"minecraft:oak_log":11},"stopped":null,"error":null,"ticks":2870,
      "trees_felled":2,"interrupts":0,"llm_calls":0}
     ```
     Bei Abbruch: `ok:false`, `stopped` ∈ {`no_source`, `no_tool`, `inventory_full`, `timeout`,
     `unreachable`, `cancelled`, `died`, `no_recipe`, `depth_limit`} und `error` als Satz.
     `gained` kommt **immer** aus `InventoryTools.count` vorher/nachher, nie aus internen Zählern.
   - `/aibrain tool <name> <json>` (greedy String) parst das JSON, ruft
     `AgentController.registry().get(name).call(bot, args)` und gibt bei `isImmediate()` das JSON
     zurück. Sonst `TaskManager.submit(task)`; das Ergebnis erscheint in `/aibrain status`.
     Jede Ausführung schreibt über `UsageMeter.addSkill` (TOK-1) einen Eintrag mit `llm_calls:0`.
2. **`gather_wood(count, radius=32, log_type=null)`**, Datei `bot/tasks/GatherWoodTask.java`, plus
   `bot/mining/TreeFeller.java` (wird von CMP-5 `tree_farm` mitbenutzt):
   - Zielwert `target = count(#minecraft:logs im Inventar) + count`. Abbruch, sobald erreicht.
   - Baumsuche: `BlockScan` nach `#minecraft:logs` (oder `log_type`). Es zählen nur Stämme mit
     natürlichen Blättern (`persistent=false`) in der 26er-Nachbarschaft der oberen Stämme. Das
     schützt Holzhäuser (KNOWN_ISSUES #23). Sortiert wird nach Pfadkosten, nicht nach Luftlinie:
     die nächsten 5 Kandidaten per `Navigator`-Probe.
   - `TreeFeller.collect(level, base)` sammelt alle Stämme eines Baums (26er-Nachbarschaft ab dem
     untersten Stamm, maximal 96). Gefällt wird von unten nach oben. Stämme über Reichweite
     (Augenhöhe + 4,5) erreicht der Bot über eine Säule aus Füllmaterial (Erde/Bruchstein aus dem
     Inventar), die er danach abbaut. Ohne Füllmaterial bleiben hohe Stämme stehen, und das
     Ergebnis führt `floating_logs_left` (die Aufräum-Gewohnheit gehört zu CMP-4).
   - Danach `CollectItemsTask(6)` für Drops und Setzlinge. Ob Setzlinge nachgepflanzt werden,
     entscheidet die S1-Gewohnheit aus CMP-4 über einen Hook `Habits.afterTreeFelled(bot, base)`.
     Ohne CMP-4 ist der Hook leer.
   - Werkzeug: Eine Axt im Inventar wird ausgerüstet. Ohne Axt geht es per Hand, ohne Abbruch.
   - Kein Baum im Radius: Der Radius wächst 32 → 64 → 96. Dazwischen läuft der Bot je eine Etappe
     von 24 Blöcken in die Richtung mit dem meisten Laub (Blätterzählung im Scan-Würfel) bzw.
     spiralförmig. Nach 96 ohne Treffer: `stopped:"no_source"`.
3. **`mine_resource(block, count, radius=32)`**, Datei `bot/tasks/MineResourceTask.java`.
   Er ersetzt die Logik von `MineNearestTask`; `mine_nearest` bleibt als Tool und delegiert intern:
   - `block` darf eine ID oder ein Tag sein. Für Erze gilt dieselbe Sichtbarkeitsregel wie in CMP-5:
     kein Würfel-Scan durch Fels, nur Blöcke an offenen Zellen (`ExposedOres` aus CMP-5).
     Oberflächenblöcke (`stone`, `sand`, `gravel`, `dirt`, Stämme) dürfen per Scan gesucht werden,
     wenn mindestens eine Seite an Luft grenzt. Für Erz in der Tiefe ist `stripmine` (CMP-5) der
     richtige Skill. `mine_resource` meldet dann `stopped:"no_source"` mit
     `hint:"use stripmine for ores below the surface"`.
   - Werkzeug-Voraussetzung über `skill/HarvestRules.java`:
     `static Optional<Item> minimumTool(BlockState s)` mit Vanilla-Logik
     (`s.requiresCorrectToolForDrops()`, Probe über `ItemStack.isCorrectToolForDrops(s)` mit
     Holz-, Stein-, Eisen- und Diamantspitzhacke). Fehlt das Werkzeug und wurde
     `mine_resource` direkt aufgerufen: `stopped:"no_tool"`, `needs:"minecraft:wooden_pickaxe"`.
     Innerhalb von `obtain_item` wird das Werkzeug vorher beschafft.
   - Drops: Ziel ist das **Drop-Item**, nicht der Block (Stein → Bruchstein). `skill/DropTable.java`
     mappt Block → erwartetes Item über die Loot-Tabelle (`LootTable` mit `LootParams` und
     Werkzeug, Probe ohne Glück) (?). Als Fallback dient die feste Tabelle aus
     `EnsureItemTask.sourceBlockFor`.
4. **`obtain_item(item, count)`**, Dateien `skill/RecipePlanner.java` (rein, unit-testbar),
   `skill/RecipeIndex.java`, `bot/tasks/ObtainItemTask.java`. `ensure_item` wird zum Alias.
   - **RecipeIndex** (einmal pro Serverstart, `SERVER_STARTED`): Für jede `CraftingRecipe` aus
     `server.getRecipeManager().getRecipes()` wird mit je einem Vertreter pro `Ingredient`
     zusammengesetzt (`recipe.assemble(input)`, wie in `CraftingHelper.findPlan`), um das
     Ergebnis-Item und die Menge zu bestimmen. Alternativ über `recipe.display()` (?). Gespeichert
     wird `Map<Item, List<RecipeOption>>` mit
     `record RecipeOption(List<IngredientReq> inputs, int outputCount, boolean needsTable)` und
     `record IngredientReq(Set<Item> anyOf, int count)`. Ofen-Rezepte (`SmeltingRecipe`) kommen in
     eine zweite Tabelle `smelting` (Phase 2, siehe Schritt 6).
   - **RecipePlanner** arbeitet ohne Minecraft-Welt auf Schnittstellen, damit er testbar bleibt:
     ```java
     public interface WorldView { int have(Item i); boolean tableNearby(); boolean furnaceNearby();
                                  Optional<Item> minimumToolFor(Item rawSource); }
     public sealed interface Step permits Gather, Craft, PlaceTable, Smelt {}
     public record Gather(Item item, int count, String sourceTag) implements Step {}
     public record Craft(Item item, int crafts, int outputPerCraft, boolean needsTable) implements Step {}
     public record PlaceTable() implements Step {}
     public record Smelt(Item item, int count) implements Step {}
     public record Plan(List<Step> steps, Map<Item,Integer> rawNeeds, int depth, String explain) {}
     public static Plan plan(Item goal, int count, WorldView w, RecipeIndex idx, SourceCatalog src);
     ```
     Algorithmus (Rezeptbaum, Tiefensuche mit Memo):
     1. `need = count − have(goal)`; ist `need ≤ 0`, ist der Plan leer.
     2. Hat `goal` eine Rohquelle (`SourceCatalog`: Block-Drop oder Mob-Drop wie in
        `EnsureItemTask.mobFor`) **und** keine billigere Rezeptoption, wird `Gather` mit
        Werkzeug-Voraussetzung geplant: `minimumToolFor` → `obtain(tool, 1)` **davor**.
     3. Sonst wird die Rezeptoption mit den geringsten Kosten gewählt. Kosten sind die Summe der
        rekursiv geschätzten Rohschritte. Vorhandene Zutaten kosten 0. Bei `anyOf` (Tags wie
        `#minecraft:planks`) wird die Variante bevorzugt, die zum vorhandenen Holz passt (Fichte →
        Fichtenbretter). Danach kommen `crafts = ceil(need / outputPerCraft)` und für jede Zutat
        `obtain(zutat, crafts × count)` sowie `PlaceTable`, wenn `needsTable` gilt, keine Werkbank
        in 4 Blöcken steht und keine im Inventar liegt (dann vorher `obtain(crafting_table, 1)`).
     4. Zyklen (Block ↔ Barren, Bretter ↔ Platten) verhindert eine `visiting`-Menge. Tiefe ≤ 8.
        Darüber gilt `stopped:"depth_limit"`.
     5. Der Plan wird topologisch sortiert: Werkzeuge zuerst, dann Sammeln gruppiert nach Quelle,
        dann Craften von unten nach oben.
   - **ObtainItemTask** führt die Schritte nacheinander als Kind-Tasks aus (`GatherWoodTask` für
     `#logs`, `MineResourceTask`, `AttackTask` für Mob-Drops, `CraftingHelper.craft` für `Craft`,
     `PlaceBlockTask` für `PlaceTable`). **Nach jedem Schritt** wird mit dem echten Inventar neu
     geplant (Replan), weil Drops abweichen können (z. B. 2 Setzlinge statt Stöcken). Höchstens
     3 Replans ohne Fortschritt, sonst `stopped:"no_progress"`.
   - Ergebnis zusätzlich: `"plan":[{"step":"gather","item":"#minecraft:logs","count":3},
     {"step":"craft","item":"minecraft:oak_planks","crafts":3}, …]` und `"replans":1`.
5. **`follow_player(name, distance=3, duration_s=300)`** (klein, `bot/tasks/FollowTask.java`): Alle
   20 Ticks wird ein `MoveToTask` auf den Spieler gestartet, sobald er mehr als `distance + 2`
   entfernt ist. Ende nach `duration_s`, bei `/aibrain stop` oder wenn der Spieler offline ist.
   Liefert eine C1-Modi-Story einen eigenen Folgen-Modus, ersetzt der ihn (?).
6. **Schmelzen (Phase 2, optional in dieser Story)**: `Smelt`-Schritt über Ofen im Umkreis oder
   `obtain_item(furnace)` + Platzieren + `use_block`-Logik. Akzeptanz nur, wenn die Zeit reicht.
   Sonst wird es als TOK-2b nachgezogen.
7. **Tool-Schemas** (kurz halten, TOK-7):
   ```json
   {"name":"gather_wood","description":"Find trees, fell them fully and collect logs until you hold count more logs. Deterministic, handles walking and drops.",
    "parameters":{"type":"object","properties":{"count":{"type":"integer","minimum":1,"maximum":256},
      "radius":{"type":"integer","minimum":8,"maximum":96},"log_type":{"type":"string","description":"optional, e.g. minecraft:birch_log"}},
     "required":["count"],"additionalProperties":false}}
   {"name":"mine_resource","description":"Mine count drops of a surface block or tag (stone, sand, gravel, dirt, visible ores). Fails with needs=<tool> if a tool is missing.",
    "parameters":{"type":"object","properties":{"block":{"type":"string"},"count":{"type":"integer","minimum":1,"maximum":256},
      "radius":{"type":"integer","minimum":8,"maximum":96}},"required":["block","count"],"additionalProperties":false}}
   {"name":"obtain_item","description":"Get count of an item by any means: inventory, recipe tree (crafts intermediates and tools), gathering or mob drops. Use this for anything craftable.",
    "parameters":{"type":"object","properties":{"item":{"type":"string"},"count":{"type":"integer","minimum":1,"maximum":256}},
     "required":["item","count"],"additionalProperties":false}}
   ```
   Der Systemprompt bekommt zwei Sätze: „For wood call gather_wood once. For any craftable item
   call obtain_item once; it crafts intermediates and tools itself."
8. **Planer-Erklärung ohne Ausführung**: `/aibrain plan <item> <count>` gibt `Plan.explain` und die
   Schritte als JSON aus, ohne etwas zu tun. Das dient für Tests und für TOK-4 (Plan-Vorschau).

## Akzeptanzkriterien
- [ ] AC1 `./gradlew test`: `RecipePlannerTest` mit einem Fake-`RecipeIndex` (Bretter, Stöcke,
  Werkbank, Holz-/Steinspitzhacke, Fackel, Ofen): ≥ 15 Fälle, darunter leeres Inventar →
  Steinspitzhacke = [gather logs, craft planks, craft sticks, craft table, place table, craft
  wooden_pickaxe, gather cobblestone 3, craft stone_pickaxe]; vorhandene Zutaten werden nicht
  erneut beschafft; Zyklus Eisenblock ↔ Barren endet ohne Endlosschleife; Tag-Zutaten bevorzugen
  vorhandenes Holz.
- [ ] AC2 B1 `wood-10` über `/aibrain tool gather_wood {"count":10}`: **10 von 10** Läufen auf
  verschiedenen Startpunkten mit `gained ≥ 10` laut NBT, **0 LLM-Calls** (`usage.jsonl`),
  Median-Dauer ≤ 180 s (?).
- [ ] AC3 B2 `stone-10` über `mine_resource {"block":"minecraft:stone","count":10}` mit
  Holzspitzhacke: ≥ 9/10 Läufe mit `cobblestone +10`, 0 LLM-Calls.
- [ ] AC4 B3 `wooden-pickaxe` über `obtain_item` aus leerem Inventar: ≥ 9/10 Läufe, 0 LLM-Calls,
  Median ≤ 240 s (?). B8 `stone-pickaxe`: ≥ 8/10, Median ≤ 420 s (?).
- [ ] AC5 B6 `torches-8` über `obtain_item {"item":"minecraft:torch","count":8}` mit Startinventar
  2 Kohle + 1 Stamm: 10/10, 0 LLM-Calls, ≤ 30 s.
- [ ] AC6 B5 `sand-8`: ≥ 9/10 mit 0 LLM-Calls.
- [ ] AC7 Ehrliche Ergebnisse: In allen Läufen aus AC2–AC6 stimmt `gained` im Skill-JSON mit dem
  NBT-Zuwachs überein (Abweichung 0). Kein `ok:true` bei `gained < wanted`.
- [ ] AC8 Kein schwebender Stamm von gefällten Bäumen, sofern Füllmaterial vorhanden war: Nach B1
  meldet `floating_logs_left` 0, und `lab.py count_cells` findet an den gemeldeten Bäumen 0 Stämme.
- [ ] AC9 Mit Tool-Nutzung durch das LLM (Variante A' = heutiger Loop plus diese Tools) sinkt die
  Zahl der LLM-Calls bei B1, B3 und B6 gegenüber der TOK-1-Baseline um ≥ 70 % (Median), bei gleicher
  oder besserer Erfolgsquote.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/skill/RecipePlannerTest.java`, `HarvestRulesTest.java`
  (Tabellen-Test: Stein → Holzspitzhacke, Eisenerz → Steinspitzhacke, Diamanterz → Eisenspitzhacke,
  Erde → keines), `TreeFellerTest.java` (synthetische Block-Map: Eiche, 2×2-Fichte, Haus aus Stämmen
  mit `persistent=true` wird ignoriert).
- **Live:** `python3 scripts/bench.py --task B1-wood-10,B2-stone-10,B3-wooden-pickaxe,B5-sand-8,B6-torches-8,B8-stone-pickaxe --variant skill --reps 10`.
  Die Variante `skill` ruft direkt `/aibrain tool …` mit festen Argumenten aus
  `bench_tasks.json → "skill_call"` auf (neues Feld je Aufgabe). Erwartung: `usage.llm.calls == 0`
  in jedem Datensatz.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Rezeptbaum-Auflösung (Tiefensuche über `RecipeManager`) + Replan nach jedem Schritt | einfach, vollständig für Vanilla und Mod-Rezepte, schnell (< 5 ms), testbar | keine Abwägung zwischen Zielen; Schmelzen und Handeln brauchen Sonderschritte | jetzt; deckt S1/S2-Grundbedarf |
| B GOAP (A* über Weltzustands-Fakten wie `has_pickaxe`, `near_table`) | findet auch ungewöhnliche Wege, kombiniert Ziele | Fakten und Aktionen müssen modelliert werden, Suchraum wächst bei Mengen | wenn mehrere Ziele zugleich optimiert werden sollen (z. B. „Ausrüstung komplett") |
| C HTN (handgeschriebene Methoden je Aufgabe: „Steinspitzhacke = …") | sehr vorhersagbar, Expertenwissen direkt kodiert | jede Aufgabe einzeln pflegen, Mod-Items nicht abgedeckt | für Spezialfälle wie Ofen, Eisen schmelzen, Nether-Vorbereitung als Ergänzung zu A |
| D Heute: LLM plant jeden Teilschritt | flexibel | teuer, langsam, unzuverlässig (Backlog 2) | nur Rückfall für unbekannte Items |
| E Fertige Bibliothek (Baritone, Mineflayer-Plugins, AltoClef) | viel erprobte Logik | Client-Mods bzw. Node.js, Lizenz/Integration in den Server-Mod unklar (?) | als Ideenquelle (AltoClef-„Item-Katalog" steht schon Pate für `EnsureItemTask`) |

**Was wäre, wenn …**
- … ein Zombie während `gather_wood` angreift → TOK-3 pausiert den Task (`onPause`), kämpft und ruft
  danach `onResume`. Der Task bestimmt den nächsten Stamm neu, weil `target` absolut ist. Ohne TOK-3
  gilt die Übergangsregel aus CMP-5: Feind ≤ 6 Blöcke → `stopped:"hostile"` mit Position.
- … kein Baum im Umkreis 96 steht → `ok:false`, `stopped:"no_source"`, `searched_radius:96`,
  `walked:72`. Die Ausführung (TOK-4) fragt dann den Spieler oder das LLM; der Skill wandert nicht
  endlos.
- … das Inventar voll ist → vor jedem Abbau wird `InventoryTools` auf einen freien Slot oder einen
  passenden Stapel geprüft. Wenn nicht: einmal Füllmaterial über 64 wegwerfen (Erde, Kies, Granit;
  Liste wie CMP-5 `#aibrain:filler`), sonst `stopped:"inventory_full"` mit `items`.
- … der Rezeptbaum ein Item verlangt, das es nur per Handel/Loot gibt → `stopped:"no_recipe"`,
  `missing:["minecraft:name_tag"]`. Das LLM bekommt nur diese kurze Meldung.
- … Drops vom Plan abweichen (Kies statt Feuerstein, Setzling statt Stock) → der Replan nach jedem
  Schritt korrigiert das. Nach 3 Replans ohne Inventar-Fortschritt kommt `no_progress`.
- … ein Spielerbau aus Stämmen in der Nähe steht → nur Stämme mit `persistent=false`-Blättern
  zählen als Baum. Ohne Blätter (abgeerntet) wird der Stamm ignoriert.

## Risiken und offene Fragen
- API-Details in 26.3: Ob `recipe.display()` das Ergebnis direkt liefert oder nur `assemble` mit
  Vertretern geht, und wie man eine Loot-Tabelle ohne Welt-Kontext simuliert (?). Vor Schritt 3/4
  mit einem kurzen Spike klären.
- Säule bauen und abbauen ist neu und braucht Fallschutz. Wenn das zu riskant ist, bleiben hohe
  Stämme (Dschungel) zunächst stehen und werden gemeldet.
- Abgrenzung: CMP-4 (S1-Gewohnheiten: nachpflanzen, aufräumen, Fackeln) hängt sich über `Habits`
  an; CMP-5 baut `stripmine`/`tree_farm`. Diese Story baut **keine** Gewohnheiten und kein
  Stripmining.
- AI-3 Skill-Format v2: Ein gespeicherter Skill-Schritt `{"tool":"obtain_item","args":{…}}` ist mit
  dem Aktionsplan aus TOK-4 identisch. Es gibt kein zweites Format.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).

## Stand 2026-12-08 (Stundenlabor) und Fortsetzungspunkt

**Fertig und belegt**

- Rahmen (Schritt 1): Paket `skill/` (`RecipeIndex`, `RecipePlanner`, `SourceCatalog`, `DropTable`,
  `HarvestRules`, `TreeFeller`, `SkillRunner`), Tasks `GatherWoodTask`, `MineResourceTask`,
  `ObtainItemTask`, `FollowTask`, Tools in `agent/tools/SkillTools.java`,
  `/aibrain tool <name> <json>` und `/aibrain plan <item> <count>`; jede Ausführung schreibt
  `UsageMeter.addSkill` mit `llm_calls:0`. `BotTask` hat `onPause`/`onResume` (für TOK-3).
- Planer (Schritt 4): Tag-Zutaten werden nach Erreichbarkeit gewählt (vorher alphabetisch →
  `blackstone` → `no_recipe`), Werkzeuge nur einmal pro Plan (`ensure`), Zyklen/Tiefe wie gehabt.
  Beleg: `/aibrain plan minecraft:stone_pickaxe 1` → 6–7 Schritte mit `gather minecraft:cobblestone`
  (`scratch/tok2-plan-stone-pickaxe.txt`), 131 Unit-Tests grün.
- `gather_wood` (Schritt 2, ohne Säule): fällt den laufenden Baum zu Ende (kein halber Stamm),
  `floating_logs_left` zählt stehengebliebene Stämme statt Fehlversuche (`failed_breaks` separat),
  `findStandSpot` erreicht Stämme jetzt auch von tieferen Standplätzen (Reichweite 4,4 ab Augen).

**Live gemessen (Variante `skill`, 0 LLM-Calls in jedem Lauf)**

| Aufgabe | n | Ergebnis | Median-Dauer | Beleg |
|---|---|---|---|---|
| B1 `gather_wood` 10 | 3 | 3/3, `gained` 10/22/22 = NBT | 66–126 s | `state/runs.jsonl`, `scratch/bench/` |
| B2 `mine_resource` stone 10 | 2 | 2/2, `cobblestone +10` = NBT | ~120 s | `state/runs.jsonl` |
| B5 sand 8, B6 torches 8, B3 wooden pickaxe, B8 stone pickaxe | 2 | siehe `state/runs.jsonl` (`variant: skill`) | – | `scratch/bench/skill-batch1.log` |

**Weiter bei Schritt 2b: Säule aus Füllmaterial — erledigt 2026-12-08 18:49**

1. `GatherWoodTask` wählt die Säulen-Zelle **neben** dem Stamm (`choosePillarSpot`: eigene Zelle,
   sonst Nachbarzelle mit Weg), baut sie beim Klettern von oben weiter und baut sie nach dem Fällen
   von oben nach unten ab. `MineBlockTask` sammelt auf der Säule keine Drops mehr
   (`new MineBlockTask(pos, false)`); die Drops holt ein `CollectItemsTask` am Baumende.
2. `tall-tree`-Szenario (`lab.py`): 2×2×20-Fichtenstamm auf einer Plattform, 64 Erde als
   Füllmaterial, Skill direkt über `/aibrain tool gather_wood {"count":10,"radius":8}`.
   **Drei Läufe (18:35, 18:42, 18:49), alle PASS:** `gained 80/10`, `floating_logs_left 0`,
   `trees_felled 1`, `trees_abandoned 0`, `failed_breaks 0`, `columns_built 13–15`,
   `column_left 0`, `llm_calls 0`. Die Prüfung `cleared` ist unabhängig vom Skill-JSON: sie zählt
   per `fill … replace` die Stämme im Stammkasten (0 in allen drei Läufen). Läufe:
   `state/runs.jsonl` (id `tall-tree`, 18:35/18:42/18:49).
3. Zwischenstände (jeweils live gemessen, gleiche Plattform): vor dem Fix `columns_built 23`,
   `floating 41`, `gained 39` (16:17); nach der Drops-Umstellung `columns_built 12`, `floating 3`,
   `gained 77` (18:22) — die letzten drei Stämme scheiterten mit `no path to`.

**Offen (nächstes Mal):**

- **B1 im Laubdach:** Kleine Bäume, deren Stamm rundum von Laub/Stämmen umschlossen ist, haben
  keinen standfähigen Nachbarn; die Säule kann nicht starten (`no pillar …: log is not above the
  bot within 3 blocks`). AC8 im engeren Sinn („nach B1 `floating_logs_left 0`") ist damit noch
  offen, ehrlich gemeldet (18:49 `floating 8`, 18:46 `floating 321` durch vier Basen desselben
  77-Log-Riesen). Nächster Fix: oben auf den Stamm setzen oder das Laub über dem Fuß abbauen.
- Cancellation mitten im Klettern (`column_left`) ist ungetestet.
- Dann die vollen 10er-Läufe aus dem Testplan (`bench.py --task B1-wood-10,… --variant skill
  --reps 10`), AC9 (Vergleich gegen die TOK-1-Baseline) und Story-Status auf „fertig".
