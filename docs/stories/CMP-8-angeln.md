# CMP-8 · Angeln: Rute, Wurf, Biss erkennen, Einholen

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P2 |
| **Horizont** | H2 |
| **Aufwand** | M (Schritt 1 `use_item` S, Rest M) |
| **Abhängig von** | TOK-2 (Makro-Skill-Rahmen; `obtain_item` für die Rute), TOK-3 (Reflexe). **Liefert** `use_item` für CMP-7, CMP-11, CMP-12 |
| **Quelle** | TODO P2 „Angeln: Rute, Wurf, rechtzeitiges Einholen", Labor `fish-with-rod` (offen), CURRICULUM S6 (Reparatur auch per Angeln), `guides/animals/fishing.md` |
| **Status** | offen |

## User Story
Als Spieler möchte ich, dass der Companion an einem Teich angelt und mir Fisch, gelegentlich auch Schätze, mitbringt. So kommen wir zu Nahrung und langfristig zu Verzauberungen wie Reparatur, ohne dass ich daneben stehen muss.

## Ausgangslage (Ist-Zustand)
- Labor `fish-with-rod` ist offen (nie bestanden, `docs/PROGRESS.md`). Der Check `check_gained_any` kennt nur `cod`, `salmon` und `tropical_fish`, nicht aber `pufferfish`.
- Es gibt kein Tool, das ein Item „in die Luft" benutzt (Rechtsklick ohne Block). `use_block` (`CoreTools.useBlockTool()`) braucht einen Block und nimmt das Item in der Hand, ohne es zu wählen.
- Der Biss ist serverseitig im `FishingHook` sichtbar: Synchronisiertes Entity-Datum `DATA_BITING` sowie die Felder `nibble`, `timeUntilHooked` und `currentState` (?: Feldnamen in 26.3 Mojmap prüfen). Das Mod hat bisher nur `mixin/ConnectionAccessor.java`.
- Laut Wiki (`guides/animals/fishing.md`): Wartezeit 5–30 s, ohne Himmel etwa doppelt so lang, Einholfenster nach dem Biss 1–2 s (Java). Ab 32 Blöcken Abstand oder wenn der Spieler die Rute weglegt, verschwindet der Schwimmer.

## Ziel (Soll-Zustand)
- Allgemeiner Baustein `use_item` (für alle Stories): ein Item wählen und benutzen, in die Luft oder auf eine Blockfläche.
- Makro-Skill `fish` (TOK-2): Wasser wählen, hinstellen, werfen, Biss am synchronisierten Datum erkennen (das sieht auch ein menschlicher Client), im Fenster einholen, Fang einsammeln und klassifizieren, wiederholen.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0.

**Schritt 1 · Baustein `use_item`** (`agent/tools/CoreTools.java` bzw. eigene Klasse `agent/tools/ItemUseTools.java`, Logik in `bot/ItemUse.java`)
```json
{"name":"use_item","parameters":{"type":"object","properties":{
  "item":{"type":"string","description":"Item-ID, wird in die Hand genommen"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},
  "face":{"type":"string","description":"up|down|north|south|east|west; nur mit x/y/z"},
  "look_x":{"type":"number"},"look_y":{"type":"number"},"look_z":{"type":"number"}},
 "required":["item"],"additionalProperties":false}}
```
- Mit `x/y/z`: Reichweite prüfen wie `use_block` (`bot.isWithinBlockInteractionRange(pos, 1.0)`), sonst `error:"out of reach"`. Danach `InventoryTools.select(bot, item)`, `BotActions.lookAt` auf den Flächenmittelpunkt und `bot.gameMode.useItemOn(bot, level, stack, MAIN_HAND, new BlockHitResult(faceCenter, face, pos, false))`.
- Ohne Block: optional `lookAt(look_*)`, dann `bot.gameMode.useItem(bot, level, stack, MAIN_HAND)`.
- Rückgabe sofort: `{"ok":true,"result":"SUCCESS","item":"minecraft:fishing_rod","held_after":"minecraft:fishing_rod","count_before":1,"count_after":1,"block_after":"minecraft:farmland"}`.
- Java-API für Tasks: `ItemUse.useInAir(bot, item, Vec3 lookTarget)` und `ItemUse.useOn(bot, item, pos, face)`. Beide geben `InteractionResult` zurück. CMP-7, CMP-11 und CMP-12 rufen diese Methoden direkt auf.

**Schritt 2 · Accessor-Mixin** `src/main/java/gg/kai/aibrain/mixin/FishingHookAccessor.java`, eingetragen in `src/main/resources/aibrain.mixins.json`:
```java
@Mixin(FishingHook.class)
public interface FishingHookAccessor {
    @Accessor("biting") boolean aibrain$biting();          // (?) Feldname
    @Accessor("nibble") int aibrain$nibble();             // (?)
    @Accessor("currentState") Object aibrain$state();     // FishHookState BOBBING/HOOKED_IN_ENTITY/FLYING (?)
}
```
Bevorzugt wird das synchronisierte Datum `DATA_BITING` (das rendert der Client als „Abtauchen"). Ist es nicht erreichbar, gilt das Feld `biting`. Gerechnet wird mit diesem Biss-Signal, nicht mit `timeUntilHooked` (keine Vorschau, die ein Spieler nicht hat).

**Schritt 3 · Wasserwahl `bot/fishing/WaterSpot.java` (reine Logik + Level-Adapter)**
- Kandidaten im Radius 16 sind Wasser-Quellblöcke mit Luft darüber und `level.canSeeSky(pos.above())` (sonst Wartezeit ×2).
- Bewertung: Offenes Wasser (5×4×5 Wasser/Luft um den Punkt, Wiki-Regel für Schätze) gibt +3, ein Abstand von 4–8 Blöcken zur Standzelle +2. Eine Standzelle ist eine trockene, begehbare Zelle am Ufer mit freier Sichtlinie (kein fester Block im Raycast Auge → Ziel).
- Liefert `Spot(BlockPos water, BlockPos stand)` oder `null`.

**Schritt 4 · Makro-Skill `fish`** (`bot/tasks/FishTask.java`, Tool in `agent/tools/FishingTools.java`)
```json
{"name":"fish","parameters":{"type":"object","properties":{
  "catches":{"type":"integer","description":"Anzahl Fänge, Default 1, max 32"},
  "max_seconds":{"type":"integer","description":"Zeitbudget, Default 180"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"}},
 "required":[],"additionalProperties":false}}
```
Zustandsautomat:
1. `PREPARE`: Rute im Inventar? Sonst `stopped:"no_rod"` (TOK-2 `obtain_item minecraft:fishing_rod` ist Sache des LLM). Rute mit Restleben < 3 → `stopped:"rod_worn"`. `WaterSpot` wählen (oder die übergebene Position), dann `MoveToTask(stand)`.
2. `CAST`: `lookAt` auf das Wasserziel mit +0,5 Blöcke Höhenzuschlag je 4 Blöcke Distanz (Wurfbogen, Faustwert (?)), dann `ItemUse.useInAir(bot, fishing_rod, target)`. Prüfung: `bot.fishing != null`.
3. `FLYING`: bis 60 Ticks. Landet der Haken an Land oder an einem Block (`onGround()` bzw. Zustand bleibt FLYING), wird eingeholt (zweites `useItem`) und mit anderem Zielpunkt neu geworfen. Nach 3 Fehlwürfen kommt ein neuer `WaterSpot`.
4. `WAITING`: Haken schwimmt (`isInWater()`, Zustand BOBBING). Jeden Tick wird das Biss-Signal gelesen. Timeout 45 s ohne Biss → einholen und neu werfen (Vanilla-Maximum 30 s plus Annäherung 1–4 s plus Puffer).
5. `BITE`: Das Biss-Signal springt auf `true`. Eingeholt wird nach einer zufälligen menschlichen Reaktionszeit von 4–10 Ticks, aber innerhalb des Fensters (Java 20–40 Ticks): `ItemUse.useInAir(bot, fishing_rod, null)` → Vanilla `FishingHook.retrieve`.
6. `HOOKED_ENTITY`: Hängt ein Mob am Haken, wird eingeholt, neu geworfen und `hooked_entities++` gezählt.
7. `COLLECT`: 30 Ticks warten, bis das Item ankommt, dann `CollectItemsTask(6.0)`. Der Fang ergibt sich aus der Inventar-Differenz vor `BITE` und nach `COLLECT`.
8. Klassifikation in `FishingLoot.classify(Item)`: `fish` = cod, salmon, tropical_fish, pufferfish; `treasure` = bow, enchanted_book, fishing_rod mit Verzauberung, name_tag, nautilus_shell, saddle; Rest ist `junk`.
9. Wiederholen bis `catches` erreicht oder `max_seconds` abgelaufen. Der Spieler hält die Rute die ganze Zeit (sonst verschwindet der Schwimmer) und bleibt ≤ 32 Blöcke weg.

Rückgabe:
```json
{"ok":true,"casts":4,"catches":2,"caught":{"minecraft:cod":1,"minecraft:bowl":1},
 "fish":1,"junk":1,"treasure":0,"hooked_entities":0,"rod_damage":2,
 "water":[12,62,-3],"stand":[9,63,-3],"seconds":71,"stopped":"done"}
```
`stopped` ∈ `done|time|no_rod|rod_worn|no_water|inventory_full|hostile`.

**Schritt 5 · Prompt:** „To fish call fish once (it casts, waits for the bite and reels in)."

## Akzeptanzkriterien
- [ ] AC1 `fish-pond` (3 Läufe hintereinander): je Lauf `stat_get("lab_fish") ≥ 1` (Kriterium `minecraft.custom:minecraft.fish_caught`, zählt vermutlich jeden Fang inkl. Müll (?)) und zusammen mit `check_gained_any("minecraft:cod","minecraft:salmon","minecraft:tropical_fish","minecraft:pufferfish")` in mindestens 2 von 3 Läufen.
- [ ] AC2 Rute benutzt: Die `minecraft:fishing_rod` im Inventar hat `components."minecraft:damage" ≥ 1` (NBT, Parser wie `lab.inventory()` mit Komponenten).
- [ ] AC3 Kein Fehlwurf-Dauerlauf: Lauf endet vor dem Labor-Timeout, `aibrain status` zeigt `Last OK {…"stopped":"done"…}` oder `"time"`. Der Bot ist nicht ins Wasser gefallen (`position()` y ≥ Teichoberfläche).
- [ ] AC4 `use_item` (Schritt 1) live: `/aibrain tool use_item {"item":"minecraft:stone_hoe","x":X,"y":Y,"z":Z,"face":"up"}` auf Gras verwandelt die Zelle (`block_is(X,Y,Z,"minecraft:farmland")`).
- [ ] AC5 Das bestehende `fish-with-rod` (mit Craften der Rute) besteht einmal, nachdem der Check um `pufferfish` ergänzt ist.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/fishing/FishStateTest.java` (Zustandsübergänge mit simuliertem Haken: Biss → Einholen innerhalb 10 Ticks, Landwurf → Neuwurf, 45-s-Timeout), `WaterSpotTest.java` (Bewertung, Standzelle, Sichtlinie auf Fake-Raster), `FishingLootTest.java` (Klassifikation).
- **Live ohne LLM:** `/aibrain tool fish {"catches":3}` am Teich, danach `scoreboard players get AIBrain lab_fish`.
- **Labor:**
```python
{"id": "fish-pond", "title": "Am Teich angeln",
 "goal": "Werfen, Biss erkennen, einholen.",
 "task": "Catch at least one fish with the fishing rod in your inventory. Use the pond next to you.",
 "setup": ["time set day", "weather clear",
           "execute at AIBrain run fill ~-2 ~-1 ~-2 ~10 ~-1 ~6 minecraft:grass_block",
           "execute at AIBrain run fill ~-2 ~ ~-2 ~10 ~4 ~6 minecraft:air",
           "execute at AIBrain run fill ~3 ~-4 ~-2 ~9 ~-1 ~4 minecraft:water",
           "scoreboard objectives remove lab_fish",
           "scoreboard objectives add lab_fish minecraft.custom:minecraft.fish_caught"],
 "start_inventory": {"minecraft:fishing_rod": 1},
 "checks": [("caught", check_stat("lab_fish", 1)),
            ("fish", check_gained_any("minecraft:cod", "minecraft:salmon",
                                      "minecraft:tropical_fish", "minecraft:pufferfish")),
            ("rod_used", check_item_damaged("minecraft:fishing_rod", 1))],
 "timeout": 600}
```
  `check_item_damaged(item, minimum)` ist ein neuer Helfer. Er sucht im Roh-NBT des Inventars den Eintrag mit `id: "<item>"` und liest `"minecraft:damage": N`.
- **Connector (später):** Das Biss-Signal kommt aus synchronisierten Entity-Daten und lässt sich deshalb im Client-Körper (P0-3/CON) genauso lesen. Das ist hier nicht Teil der Abnahme.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Biss über synchronisiertes `DATA_BITING` / Feld `biting` per Accessor | Genau das Signal, das ein Spieler sieht; zuverlässig | Mixin, Feldnamen versionsabhängig | Standard |
| B Biss über Bewegung des Schwimmers (y-Geschwindigkeit < −0,1) | Kein Mixin, auch im Connector | Fehlalarme durch Wellen und Wasserfluss | Fallback, wenn der Accessor bricht |
| C Countdown `timeUntilHooked` auslesen | Perfektes Timing | Vorwissen, das kein Spieler hat → unfair | Nie |
| D LLM ruft `use_item` zweimal mit Wartezeit | Kein Task | Das LLM verpasst das 1–2-s-Fenster sicher (Latenz) | Nie |

**Was wäre, wenn …**
- … kein Wasser im Radius 16 ist → `stopped:"no_water"`, das LLM sucht Wasser (`scan_blocks minecraft:water` mit größerem Radius) und ruft `fish` mit `x/y/z` erneut.
- … der Haken an einem Seerosenblatt, Boot oder Mob hängt → Zustand `HOOKED_IN_ENTITY` oder kein Schwimmen: einholen, neu zielen, maximal 3 Fehlwürfe pro Platz.
- … der Fang über das Wasser hinausfliegt und am Ufer liegen bleibt → `CollectItemsTask(6.0)`. Fehlt der Fang danach, ist das `lost_catch++` und kein Fehler.
- … das Inventar voll ist → Vanilla lässt das Item fallen. Erkennt der Task das (Inventardiff 0, Item-Entity in der Nähe), kommt `stopped:"inventory_full"`.
- … Regen oder Nacht einsetzt → Regen verkürzt die Wartezeit, Nacht ändert nichts. Feinde in der Nacht übernimmt TOK-3.
- … die Rute fast kaputt ist → Abbruch bei Restleben < 3, damit eine verzauberte Rute nicht verloren geht.

## Risiken und offene Fragen
- Feldnamen `biting`, `nibble`, `currentState` und der Name des Zustand-Enums in 26.3 (?).
- Zählt `fish_caught` auch Müll und Schätze (?). AC1 kombiniert deshalb Stat und Fisch-Item.
- Eignet sich die Wurfbogen-Faustregel, oder braucht es eine kleine Ballistik-Rechnung (?).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
