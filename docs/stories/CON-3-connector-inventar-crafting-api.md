# CON-3 · Connector-API: Inventar, Ausrüsten, Ablegen, Crafting

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage; Crafting allein ~2 Tage) |
| **Abhängig von** | CON-2 (Aktionsprotokoll `seq`/`status`, Gson-JSON in neuen Endpunkten, `/use` auf Blöcke für den Werktisch) |
| **Quelle** | TODO P1-2, KNOWN_ISSUES #5 („Crafting im Client ist aufwendig"), KNOWN_ISSUES #17 (Inventar nach `drop` veraltet) |
| **Status** | offen |

## User Story
Als Agent auf einem fremden Server möchte ich das Inventar des Connector-Spielers lesen, Gegenstände in die
Hand nehmen, ablegen und craften, damit der Remote-Körper dieselben Grundaufgaben (Holz → Bretter →
Werkbank → Werkzeug) schafft wie der lokale Körper.

## Ausgangslage (Ist-Zustand)
- `ConnectorClient` kennt das Inventar nur in `selectHotbar(Minecraft, String)`: Suche in den Hotbar-Slots
  0–8 (`HOTBAR_SIZE = 9`), `setSelectedSlot`. Liegt das Item im Rucksack, antwortet `/place?item=` mit
  `item not in hotbar`. Es gibt kein `/inventory`, `/equip`, `/drop`, `/craft`.
- Der Server-Mod crafted direkt im Server-Inventar (`src/main/java/gg/kai/aibrain/bot/CraftingHelper.java`,
  `craft(AIBrainPlayer, Item, int)` mit Platzprüfung `canHold`, Werkbank-Platzierung, Fehlertexten). Das geht
  am Client nicht: Der Client darf Slots nur über Container-Klicks ändern, die der Server bestätigt.
- Verfügbare Client-API in 26.3 (geprüft mit `javap`):
  - `MultiPlayerGameMode.handleContainerInput(int containerId, int slot, int button, ContainerInput input, Player)`
    (Nachfolger von `handleInventoryMouseClick`; `ContainerInput` = `PICKUP, QUICK_MOVE, SWAP, CLONE, THROW, QUICK_CRAFT, PICKUP_ALL`).
  - `MultiPlayerGameMode.handlePlaceRecipe(int containerId, RecipeDisplayId, boolean useMaxItems)`.
  - `MultiPlayerGameMode.dropItem(LocalPlayer, boolean fullStack)` (wirft den gewählten Hotbar-Slot).
  - `LocalPlayer.getRecipeBook()` → `ClientRecipeBook.getCollections()` → `RecipeCollection.getRecipes()` →
    `RecipeDisplayEntry` mit `id()`, `resultItems(ContextMap)`, `canCraft(StackedItemContents)`, `craftingRequirements()`.
  - `Inventory.fillStackedContents(StackedItemContents)`, `InventoryMenu.CONTAINER_ID`, `RESULT_SLOT`,
    `CRAFT_SLOT_START`, `INV_SLOT_START`, `USE_ROW_SLOT_START`, `SHIELD_SLOT`.
  - `LocalPlayer.closeContainer()`, `MultiPlayerGameMode.useItemOn(...)` (Werkbank öffnen).
- Das 26.3-Client-Jar enthält 2044 Rezept-JSONs unter `data/minecraft/recipe/` (geprüft mit `unzip -l`).

## Ziel (Soll-Zustand)
- `/inventory` zeigt alle Slots mit Menge, Haltbarkeit, Auswahl und freiem Platz, identisch zur Server-Sicht (NBT).
- `/equip` legt ein Item aus dem ganzen Inventar in die Hand (Rucksack → Hotbar-Tausch) oder in Rüstung/Offhand.
- `/drop` wirft eine gewünschte Menge eines Items.
- `/craft` stellt ein Item her: 2×2 im Inventar, 3×3 an einer Werkbank in Reichweite (optional selbst platziert),
  mit ehrlicher Meldung bei fehlenden Zutaten, fehlendem Rezept oder vollem Inventar.
- Alle Ergebnisse werden erst nach Server-Bestätigung (Slot-Update) gemeldet, nicht nach der Client-Vorhersage.

## Umsetzung
1. **Neue Klasse `connector/mod/src/main/java/gg/kai/connector/InventoryView.java`** (neu, reine Lesefunktionen):
   ```java
   static JsonObject snapshot(LocalPlayer player)   // für /inventory
   static int findSlot(Inventory inv, String itemId)              // erster Slot 0..35, -1
   static int count(Inventory inv, String itemId)
   static int menuSlotFor(int inventorySlot)   // Inventar-Index → InventoryMenu-Slot (0–8 → 36–44, 9–35 → 9–35, 40 → 45)
   ```
   `menuSlotFor` ist rein arithmetisch und wird unit-getestet; die Konstanten kommen aus `InventoryMenu`.
2. **`GET /inventory`** (Client-Thread via `onClientThread`):
   ```json
   {"ok":true,"selected":0,"held":"minecraft:iron_sword","free":22,
    "slots":[{"slot":0,"id":"minecraft:iron_sword","count":1,"damage":12,"maxDamage":250},
             {"slot":9,"id":"minecraft:oak_log","count":12}],
    "items":{"minecraft:iron_sword":1,"minecraft:oak_log":12},
    "armor":{"head":"empty","chest":"minecraft:leather_chestplate","legs":"empty","feet":"empty"},
    "offhand":"empty","containerOpen":false,"stateId":431}
   ```
   `items` hat dasselbe Format wie `InventoryTools.summary` im Server-Mod (für CON-4). `stateId` ist die
   `containerMenu.getStateId()` und hilft zu erkennen, ob der Server seit dem letzten Lesen etwas geändert hat.
3. **Neue Klasse `connector/mod/src/main/java/gg/kai/connector/InventoryAction.java`** (neu): kleine Tick-Aktionen
   mit Bestätigung. Jede Aktion sendet Klicks, wartet bis zu 20 Ticks auf eine neue `stateId` bzw. den
   erwarteten Slot-Inhalt und meldet sonst `failed: server did not confirm`.
4. **`GET /equip?item=minecraft:iron_sword&slot=mainhand|offhand|head|chest|legs|feet`** (Default `mainhand`):
   - `mainhand`: Item in Hotbar → `setSelectedSlot`; im Rucksack → `handleContainerInput(0, menuSlotFor(slot), selected, SWAP, player)`
     (Taste-Zahl-Tausch wie ein Spieler mit Taste 1–9), dann auswählen.
   - Rüstung: `QUICK_MOVE` auf den Rucksack-Slot (Vanilla legt Rüstung per Shift-Klick an).
   - `offhand`: `SWAP` mit `button = 40` (Offhand-Tausch, Taste F) (?, Button-Wert 40 für Offhand im Container-Input live prüfen).
   - Erfolg: `detail="equipped minecraft:iron_sword in mainhand"`, sonst `failed: item not in inventory`.
5. **`GET /drop?item=minecraft:dirt&count=64`** (Default 1; `count=all`):
   - Pro Stack: wenn Menge ≤ Rest → `handleContainerInput(0, menuSlot, 1, THROW, player)` (ganzer Stack);
     sonst einzeln `THROW` mit Button 0 je Stück (max. 64 Klicks pro Aufruf, 1 Klick pro Tick, damit der
     `getDropSpamThrottler()` des Clients nicht greift).
   - Vor dem Werfen Blick 30° nach unten und vom Spieler weg, damit die Items nicht sofort wieder aufgehoben
     werden (siehe BACKLOG-Erledigt „`drop` legte Items vor die Füße …"; Vanilla-Pickup-Delay gilt auch hier).
   - Erfolg: `detail="dropped 64 minecraft:dirt"`, `result={"dropped":64,"remaining":0}` erst nach bestätigter Mengenänderung.
6. **`GET /craft?item=minecraft:oak_planks&count=4&table=auto|x,y,z|none`** (neu, Klasse `CraftAction`):
   1. Rezept finden: über `player.getRecipeBook().getCollections()` alle `RecipeDisplayEntry`, deren
      `resultItems(SlotDisplayContext.fromLevel(level))` das Ziel-Item enthält (?, Fabrikmethode für den `ContextMap` live prüfen).
   2. Machbarkeit: `StackedItemContents` füllen (`player.getInventory().fillStackedContents(contents)`), `entry.canCraft(contents)`.
      Kein Eintrag → `failed: recipe not unlocked in recipe book: <item>`; nicht machbar → `failed: ingredients missing for <item>`
      plus `"needs":[…]` aus `craftingRequirements()`.
   3. Rastergröße: Kategorie/Display 2×2-fähig → `containerId = InventoryMenu.CONTAINER_ID` (0). Sonst Werkbank:
      `table=x,y,z` oder `auto` = nächste `minecraft:crafting_table` im Radius 4 (Client-Chunkdaten); ohne Werkbank
      und mit einer im Inventar → über die vorhandene `/place`-Logik setzen (wie `CraftingHelper` es serverseitig tut);
      dann `useItemOn` auf die Werkbank (wie `/use`, ohne Sneak) und auf `player.containerMenu` vom Typ `CraftingMenu` warten (≤ 20 Ticks).
   4. Pro Durchgang: Platzprüfung (freier Slot oder Stapel mit Platz für das Ergebnis, sonst
      `failed: inventory full - nothing was crafted`, wie `CraftingHelper`), dann
      `handlePlaceRecipe(containerId, entry.id(), false)`, warten bis der Ergebnis-Slot (`RESULT_SLOT` = 0) nicht leer ist (≤ 20 Ticks),
      dann `handleContainerInput(containerId, 0, 0, QUICK_MOVE, player)`; Erfolg erst, wenn die Inventarmenge des Ergebnisses gestiegen ist.
   5. Am Ende Rest im Raster zurück ins Inventar (`QUICK_MOVE` auf Slots 1–4 bzw. 1–9) und `player.closeContainer()`.
   6. Ergebnis: `detail="crafted 4 minecraft:oak_planks"`, `result={"crafted":4,"requested":4,"item":"…","placed_table":[x,y,z]|null,"free":n}`.
      Teilmengen: `ok`, aber `note:"ran out of ingredients after 2"`.
7. **Fallback ohne Rezeptbuch** (nur wenn Schritt 6.1 leer bleibt, Konfigschalter `-Dconnector.craft.jarRecipes=true`, Default aus):
   Rezept-JSON aus dem eigenen Classpath laden (`/data/minecraft/recipe/<name>.json`), Form auf das Raster legen und die
   Zutaten per `PICKUP`-Klicks einzeln platzieren. Nur für Vanilla-Rezepte; Mod-Rezepte bleiben dem Rezeptbuch überlassen.
8. **`/state`** bekommt `"held"` und `"free"` (aus `InventoryView`), damit CON-4 `withState` ohne Extra-Anfrage füllen kann.
9. **`docs/CONNECTOR.md`**: API-Tabelle ergänzen; Abschnitt „Crafting: warum über das Rezeptbuch".

## Akzeptanzkriterien
- [ ] AC1 Build `connector/mod` grün, neue Unit-Tests grün.
- [ ] AC2 RCON `give <bot> minecraft:oak_log 3` → `curl :18799/inventory` zeigt `"minecraft:oak_log":3`, und RCON `data get entity <bot> Inventory` nennt dieselbe Menge (Prüfung mit `scripts/nbt_inventory.py`).
- [ ] AC3 `/equip?item=minecraft:iron_sword` mit Schwert in Slot 20 → RCON `data get entity <bot> SelectedItem` zeigt `minecraft:iron_sword`.
- [ ] AC4 `/drop?item=minecraft:dirt&count=10` bei 64 Erde → NBT zeigt 54 Erde; RCON `execute if entity @e[type=item,distance=..5]` vom Bot aus erfolgreich; `/inventory` meldet 54 nach Abschluss (Gegenprobe zu KNOWN_ISSUES #17).
- [ ] AC5 Start mit leerem Inventar + 3 `oak_log`, ohne Cheats danach: `/craft?item=minecraft:oak_planks&count=3` → NBT 12 Bretter, 0 Stämme; `/craft?item=minecraft:crafting_table` → NBT 1 Werkbank; `/craft?item=minecraft:stick&count=1` → NBT 4 Stöcke; `/craft?item=minecraft:wooden_pickaxe&table=auto` → NBT 1 Holzspitzhacke, Werkbank steht laut `execute if block` in Reichweite.
- [ ] AC6 Volles Inventar (36/36) → `/craft` meldet `failed: inventory full - nothing was crafted`; NBT unverändert.
- [ ] AC7 `/craft?item=minecraft:diamond_pickaxe` ohne Diamanten → `failed: ingredients missing …`, keine Slot-Änderung, kein offener Container danach (`containerOpen:false`).

## Testplan
- **Unit:** `connector/mod/src/test/java/gg/kai/connector/`
  - `InventorySlotMapTest`: `menuSlotFor` für 0, 8, 9, 35, 40.
  - `DropPlanTest`: Planung der Klicks für `count` über mehrere Stacks (ganze Stacks THROW+1, Rest einzeln), Obergrenze 64 Klicks.
  - `CraftPlanTest`: reine Entscheidung `needsTable`, `fitsResult(freeSlots, partialStacks, result)`, Teilmengen-Notiz.
  - Rezeptsuche ist an echte Registries gebunden → nur live geprüft.
- **Live:** `scripts/connector_inventory_test.py` (neu): leeres Inventar per frischem Namen (wie `survival_test.py`),
  `give` nur für die Startstämme, danach AC2–AC7 in Reihe, jede Prüfung per RCON/NBT; Lauf als `connector-craft` in `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Rezeptbuch-Packet (`handlePlaceRecipe`) + Shift-Klick auf das Ergebnis | Genau der Weg eines Spielers mit Rezeptbuch, Server prüft und füllt das Raster, Mod-Rezepte funktionieren | Nur freigeschaltete Rezepte (?), Warten auf Server-Bestätigung | Standard |
| B: Manuelle Slot-Klicks nach Rezept-JSON aus dem Jar | Unabhängig vom Rezeptbuch | Keine Mod-Rezepte, viele Klicks (Spam-Risiko), Tags/Alternativzutaten selbst auflösen | Als Fallback (Schritt 7) |
| C: Crafting über den Server-Mod (`CraftingHelper`) | Schon fertig | Nur auf eigenen Servern; widerspricht dem Connector-Zweck | Nie für fremde Server |

**Was wäre, wenn …**
- … ein Rezept noch nicht im Rezeptbuch steht (Server-Gamerule `doLimitedCrafting` oder frischer Spieler) → `failed: recipe not unlocked`, mit Fallback-Schalter B; bei `doLimitedCrafting=true` lehnt auch der Server manuelles Craften ab (?) → ehrlich melden.
- … der Server ein Inventar-Plugin nutzt (Klicks verzögert/abgelehnt) → Bestätigungs-Timeout 20 Ticks pro Schritt, dann `failed: server did not confirm` und `closeContainer()`; kein Weiterklicken auf unbekanntem Zustand.
- … während des Craftens ein Mob angreift oder der Bot stirbt → Aktion bricht beim Tod ab (`failed: died`), Container wird geschlossen; das Raster gibt Vanilla beim Schließen zurück ins Inventar.
- … ein Item über `/drop` sofort wieder eingesammelt wird → Ergebnis vergleicht Menge nach 10 Ticks; steigt sie wieder, `note:"picked up again"`, Agent soll weggehen.
- … Bretter in mehreren Holzarten möglich sind → Rezeptauswahl bevorzugt die Holzart mit der größten Menge im Inventar (gleiches Verhalten wie der Spieler mit Rezeptbuch, das die erste machbare Variante nimmt (?)).

## Risiken und offene Fragen
- (?) Genaue Button-Werte für Offhand-`SWAP` im 26.3-Container-Input.
- (?) Ob `handlePlaceRecipe` für noch nicht „gesehene" Rezepte vom Server abgelehnt wird; erster Live-Test klärt das.
- Bedienung über Container-Klicks ist für Anti-Cheat unauffällig, solange ≤ 1 Klick pro Tick bleibt.
- Öfen/Schmelzen sind **nicht** Teil dieser Story (eigene Story nach CON-3).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #5 vollständig geschlossen (zusammen mit CON-2), `docs/CONNECTOR.md` aktualisiert.
