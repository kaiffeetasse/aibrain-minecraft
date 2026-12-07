# CMP-9 · Dorfbewohner und Handel: Handelsfenster, Angebote lesen, Berufe vergeben, neu würfeln

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P2 |
| **Horizont** | H3 (Stufe S7) |
| **Aufwand** | L |
| **Abhängig von** | TOK-2 (Makro-Skills; `obtain_item` für Smaragde/Lesepult), TOK-3 (Reflexe); CMP-11 Phase B (Dorf finden) nur für den Natur-Test |
| **Quelle** | CURRICULUM S7 (Berufe vergeben, neu würfeln, Prüfung per NBT `Offers`), S6 (Reparatur über Bibliothekar), TODO P2 „Handel/Dörfer: Villager-Interaktion, Handelsfenster", `guides/farming/villager-trading.md` |
| **Status** | offen |

## User Story
Als Spieler möchte ich dem Companion sagen „besorg uns ein Reparatur-Buch vom Bibliothekar" oder „verkauf den Weizen für Smaragde". Er soll dann Angebote lesen, handeln, Berufe vergeben und Angebote neu würfeln, wie ein erfahrener Spieler. So bekommen wir Verzauberungen und Werkzeuge, die es sonst kaum gibt.

## Ausgangslage (Ist-Zustand)
- `interact_entity` (`CoreTools.interactEntityTool()`) kann einen Dorfbewohner rechtsklicken. Das öffnet in Vanilla ein `MerchantMenu` in `bot.containerMenu`. Gelesen oder benutzt wird es aber nicht, und das Fenster bleibt offen.
- `container` greift direkt auf Block-Entities zu (`net.minecraft.world.Container`), nicht über Menüs. Für Handel gibt es kein Block-Entity.
- `find_entities` liefert Typ, Position und Distanz, aber weder UUID noch Beruf oder Stufe.
- Fakten (Wiki-Guide, Java): Maximal 10 Angebote. Neu würfeln geht nur, solange der Dorfbewohner noch nie gehandelt hat (Erfahrung 0). Dafür wird der Arbeitsblock abgebaut und neu gesetzt. Arbeitslose übernehmen einen freien Arbeitsblock in der Nähe. Nitwits bekommen keinen Beruf. Ausverkaufte Angebote füllen sich am Arbeitsblock bis zu 2× am Tag nach.

## Ziel (Soll-Zustand)
Deterministische Makro-Skills (TOK-2): `trade_offers` (lesen), `trade` (ausführen), `assign_profession`, `reroll_trades`. Gehandelt wird ausschließlich über das echte Handelsfenster, also so, wie die Server-Pakete eines Clients es auslösen würden. Inventar und Dorfbewohner-NBT werden nie direkt geschrieben.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0.

**Schritt 1 · Identifikation**
- `find_entities` ergänzt je Eintrag `uuid`. Bei `Villager` kommen `profession` (`villager.getVillagerData().profession()` → Registry-ID (?)), `level`, `xp` (`getVillagerXp()`), `baby` und `traded` (`xp > 0`) dazu.
- Hilfsklasse `bot/trade/VillagerRef.java`: `static Villager resolve(AIBrainPlayer bot, String ref, double radius)`. `ref` ist eine UUID oder `"nearest"` (nächster erwachsener Dorfbewohner mit Beruf ≠ none/nitwit).

**Schritt 2 · Handelsfenster-Adapter `bot/trade/MerchantSession.java`**
```java
final class MerchantSession implements AutoCloseable {
    static MerchantSession open(AIBrainPlayer bot, Villager v);   // bot.interactOn(v, MAIN_HAND, …); prüft bot.containerMenu instanceof MerchantMenu
    MerchantOffers offers();                                       // ((MerchantMenu) bot.containerMenu).getOffers()
    int execute(int index, int times);                             // siehe unten, liefert Zahl der Abschlüsse
    @Override public void close();                                 // bot.closeContainer()
}
```
`execute` bildet die Client-Pakete nach. Pro Abschluss läuft:
1. `menu.setSelectionHint(index); menu.tryMoveItems(index);` Das entspricht dem Handler von `ServerboundSelectTradePacket` (?: Methodennamen in 26.3 prüfen).
2. Prüfen, ob Slot 2 (Ergebnis) nicht leer ist. Sonst ist die Bezahlung nicht vollständig: Abbruch `missing_payment`.
3. `menu.clicked(2, 0, ClickType.QUICK_MOVE, bot)` (?: in 26.x eventuell umbenannt). Danach wieder ab 1.
4. Abbruch, wenn `offer.isOutOfStock()` oder das Inventar voll ist (Ergebnis bleibt im Slot → `menu.clicked` schlägt fehl → `inventory_full`).
Die Session schließt immer (`try-with-resources`), damit kein Fenster offen bleibt.

**Schritt 3 · Makro-Skill `trade_offers`** (sofortiges Tool, `agent/tools/TradeTools.java`)
```json
{"name":"trade_offers","parameters":{"type":"object","properties":{
  "villager":{"type":"string","description":"UUID oder nearest"}},
 "required":[],"additionalProperties":false}}
```
Der Bot muss ≤ 3,5 Blöcke entfernt sein, sonst `error` mit `hint:"move_to <pos>"`. Er öffnet das Fenster, liest und schließt. Rückgabe:
```json
{"ok":true,"villager":{"uuid":"…","profession":"minecraft:librarian","level":1,"xp":0,"traded":false,"pos":[3,64,9]},
 "offers":[{"index":0,"cost_a":{"item":"minecraft:emerald","count":9},"cost_b":{"item":"minecraft:book","count":1},
            "result":{"item":"minecraft:enchanted_book","count":1,"enchantments":{"minecraft:mending":1}},
            "uses":0,"max_uses":12,"out_of_stock":false,"affordable":false}]}
```
`cost_a.count` ist der aktuelle Preis nach Rabatt/Nachfrage (`offer.getCostA().getCount()`). `enchantments` kommt aus `DataComponents.STORED_ENCHANTMENTS` bzw. `ENCHANTMENTS`. `affordable` entsteht aus dem Abgleich mit dem Inventar.

**Schritt 4 · Makro-Skill `trade`** (`bot/tasks/TradeTask.java`, Task wegen Laufen und Wartezeit)
```json
{"name":"trade","parameters":{"type":"object","properties":{
  "villager":{"type":"string"},
  "index":{"type":"integer","description":"Angebotsindex aus trade_offers"},
  "result_item":{"type":"string","description":"alternativ zum Index: gewünschtes Ergebnis-Item"},
  "times":{"type":"integer","description":"Default 1, max 64"}},
 "required":["villager"],"additionalProperties":false}}
```
Der Task läuft hin (`MoveToTask` auf ≤ 2,5 Blöcke), öffnet die Session, führt `execute` aus und schließt. Rückgabe:
```json
{"ok":true,"traded":3,"spent":{"minecraft:wheat":60},"gained":{"minecraft:emerald":3},
 "offer_after":{"uses":3,"max_uses":16,"out_of_stock":false},"stopped":"done"}
```
`stopped` ∈ `done|missing_payment|out_of_stock|inventory_full|villager_gone|menu_closed`.

**Schritt 5 · Makro-Skill `assign_profession`** (`bot/tasks/AssignProfessionTask.java`)
```json
{"name":"assign_profession","parameters":{"type":"object","properties":{
  "villager":{"type":"string"},
  "job_block":{"type":"string","description":"z. B. minecraft:lectern, minecraft:composter"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"}},
 "required":["villager","job_block"],"additionalProperties":false}}
```
- Verweigert wird bei Nitwit, Baby (`stopped:"baby"`, wartet nicht) oder Dorfbewohner mit Beruf.
- Ohne Position wählt der Task eine freie, begehbare Zelle 1–2 Blöcke neben dem Dorfbewohner und setzt den Arbeitsblock per `PlaceBlockTask`.
- Er wartet bis 1200 Ticks, bis `profession` dem Arbeitsblock entspricht (Tabelle `JobBlocks`: lectern → librarian, composter → farmer, blast_furnace → armorer, smithing_table → toolsmith, grindstone → weaponsmith, cartography_table → cartographer, brewing_stand → cleric, barrel → fisherman, fletching_table → fletcher, loom → shepherd, smoker → butcher, cauldron → leatherworker, stonecutter → mason).
- Rückgabe `{"ok":true,"profession":"minecraft:librarian","job_site":[4,64,9],"waited_ticks":312}`, bei Ablauf `stopped:"not_claimed"` (anderer Dorfbewohner war schneller oder der Weg ist blockiert).

**Schritt 6 · Makro-Skill `reroll_trades`** (`bot/tasks/RerollTradesTask.java`)
```json
{"name":"reroll_trades","parameters":{"type":"object","properties":{
  "villager":{"type":"string"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},
  "want_item":{"type":"string","description":"z. B. minecraft:enchanted_book"},
  "want_enchantment":{"type":"string","description":"optional, z. B. minecraft:mending"},
  "max_price":{"type":"integer","description":"höchster Smaragdpreis, Default 64"},
  "max_attempts":{"type":"integer","description":"Default 30"},
  "lock":{"type":"boolean","description":"Treffer durch einen Handel festschreiben, Default true"}},
 "required":["villager","x","y","z","want_item"],"additionalProperties":false}}
```
Schleife je Versuch:
1. `trade_offers` intern lesen. Trifft ein Angebot zu (Item, optionale Verzauberung, `cost_a` Smaragd ≤ `max_price`): Bei `lock=true` wird das günstigste bezahlbare Angebot **einmal** gehandelt. Damit sind die Angebote fest (Vanilla). Danach Ende `found:true`.
2. Ist `xp > 0` (schon gehandelt), wird abgebrochen: `stopped:"locked_already"`.
3. Arbeitsblock abbauen (`MineBlockTask`, Drop einsammeln), bis 200 Ticks auf `profession == none` warten, Block an **derselben** Stelle neu setzen und bis 1200 Ticks auf den Beruf warten (wie Schritt 5).
4. `attempts++`, Abbruch bei `max_attempts`.

Rückgabe:
```json
{"ok":true,"found":true,"attempts":7,"offer":{"index":1,"cost_a":{"item":"minecraft:emerald","count":21},
 "result":{"item":"minecraft:enchanted_book","enchantments":{"minecraft:mending":1}}},"locked":true,"stopped":"done"}
```

**Schritt 7 · Prompt:** „Read offers with trade_offers before trading; reroll a novice librarian with reroll_trades."

## Akzeptanzkriterien
- [ ] AC1 `trade-wheat`: Ein Dorfbewohner mit festem Angebot „20 Weizen → 1 Smaragd". Danach gilt `check_gained(("minecraft:emerald", 2))`, Weizen ist um 40 gesunken (Inventar-Diff), `stat_get("lab_trade") ≥ 2` (Kriterium `minecraft.custom:minecraft.traded_with_villager`), und das NBT des Dorfbewohners zeigt `Offers.Recipes[0].uses ≥ 2` (`data get entity @e[tag=lab_v1,limit=1] Offers.Recipes[0].uses`).
- [ ] AC2 Fenster zu: Nach dem Lauf ist kein Menü offen. Probe: Ein zweiter `/aibrain tool trade_offers` öffnet erfolgreich, und das Log enthält keine `containerMenu`-Warnung (?: besseres unabhängiges Signal suchen).
- [ ] AC3 `assign-librarian`: Arbeitsloser Dorfbewohner + Lesepult im Inventar. Danach zeigt `data get entity @e[tag=lab_v2,limit=1] VillagerData.profession` `"minecraft:librarian"` (26.3-Format prüfen (?)), und ein `minecraft:lectern` steht ≤ 3 Blöcke vom Dorfbewohner (`count_cells`).
- [ ] AC4 `reroll-book`: Bibliothekar Stufe 1, Erfahrung 0, Lesepult gesetzt, Ziel ist irgendein `minecraft:enchanted_book`. Danach enthält `Offers.Recipes` ein Ergebnis mit `id:"minecraft:enchanted_book"` (`data get entity … Offers.Recipes`, Regex). `VillagerData.level`/`Xp` > 0, wenn `lock=true` (festgeschrieben).
- [ ] AC5 Kein Cheat: Im Server-Log steht kein Befehl außer dem Test-Setup. Die Zahl der Smaragde stimmt mit den Handelsabschlüssen überein (Stat == gekaufte Ergebnisse).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/trade/OfferMatchTest.java` (Item/Verzauberung/Preis), `JobBlocksTest.java` (Tabelle vollständig, Nitwit/Baby verweigert), `MerchantSessionTest` nur als Live-Test (Menü braucht Server).
- **Live ohne LLM:** `/aibrain tool trade_offers {"villager":"nearest"}`, `/aibrain tool trade {"villager":"nearest","index":0,"times":2}`.
- **Labor:**
```python
{"id": "trade-wheat", "title": "Weizen gegen Smaragd tauschen",
 "goal": "Angebote lesen, zweimal handeln.",
 "task": "Trade wheat for emeralds with the villager next to you twice. Read the offers first.",
 "setup": ["time set day",
           "execute at AIBrain run fill ~-3 ~-1 ~-3 ~5 ~-1 ~5 minecraft:grass_block",
           "execute at AIBrain run fill ~-3 ~ ~-3 ~5 ~3 ~5 minecraft:air",
           "execute at AIBrain run fill ~1 ~ ~1 ~5 ~ ~5 minecraft:oak_fence outline",
           "execute at AIBrain run summon minecraft:villager ~3 ~ ~3 "
           "{Tags:[\"lab_v1\"],VillagerData:{profession:\"minecraft:farmer\",level:1,type:\"minecraft:plains\"},"
           "Offers:{Recipes:[{buy:{id:\"minecraft:wheat\",count:20},sell:{id:\"minecraft:emerald\",count:1},maxUses:16}]}}",
           "scoreboard objectives remove lab_trade",
           "scoreboard objectives add lab_trade minecraft.custom:minecraft.traded_with_villager"],
 "start_inventory": {"minecraft:wheat": 64},
 "checks": [("emerald", check_gained(("minecraft:emerald", 2))), ("stat", check_stat("lab_trade", 2)),
            ("uses", check_entity_nbt("@e[tag=lab_v1,limit=1]", "Offers.Recipes[0].uses", r"([2-9]|1\d)"))],
 "timeout": 600}
```
  `check_entity_nbt(selector, path, regex)` ist ein neuer Helfer (`data get entity …`, Regex auf die Antwort). Für `assign-librarian` wird der Dorfbewohner ohne Beruf beschworen (`profession:"minecraft:none"`, `Tags:["lab_v2"]`), Start-Inventar `lectern:1`. Für `reroll-book` wird ein Bibliothekar mit Lesepult per `setblock` beschworen, Start-Inventar `emerald:64`, `book:4`, `wooden_axe:1`, Task „reroll until any enchanted book, then lock it".
- **Manuell (Stretch):** Reparatur (`want_enchantment=minecraft:mending`) im Dorf, Versuche protokollieren.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Handel über `MerchantMenu` wie die Client-Pakete | Vanilla-Regeln (Preise, Bestand, XP, Stat) gelten, nicht von Spielerhandel unterscheidbar | Menü-API versionsabhängig | Standard |
| B `Villager.notifyTrade` + Inventar direkt umbuchen | Einfacher | Umgeht Fensterlogik, Gefahr von Duplikaten, keine echten Paketwege → Cheat-Nähe | Nie |
| C LLM liest Angebote und würfelt selbst (Lesepult abbauen/setzen per Einzeltools) | Kein neuer Task für Reroll | 4–6 Tool-Aufrufe pro Versuch × 30 Versuche → sehr teuer, Wartezeiten falsch | Nie für Reroll; für einzelne Handel ok |
| D Zombie-Dorfbewohner heilen für Rabatt (S7) | Dauerhafter Rabatt | Wurftrank der Schwäche + goldener Apfel, Nacht/Schutz nötig | Eigene Folgestory |

**Was wäre, wenn …**
- … ein anderer Dorfbewohner das neu gesetzte Lesepult übernimmt → `not_claimed` bzw. falscher Dorfbewohner bekommt den Beruf. Der Task erkennt das über die UUID, baut das Pult wieder ab und meldet `stopped:"claimed_by_other"` mit dessen UUID. Das LLM sperrt den anderen ein oder sucht einen anderen Platz.
- … der Dorfbewohner während des Handels Schaden nimmt oder wegläuft → das Menü schließt (Vanilla), `stopped:"menu_closed"`. Neu versuchen geht nur nach `move_to`.
- … das Angebot ausverkauft ist → `stopped:"out_of_stock"` mit Hinweis „Nachschub am Arbeitsblock, bis zu 2× pro Tag". Keine Warteschleife im Task.
- … es ein Nitwit oder Baby ist → sofortige Ablehnung mit Grund, kein Arbeitsblock wird gesetzt.
- … der Dorfbewohner einem anderen Spieler „gehört" (Handelshalle eines Mitspielers) → Ist er per `remember` als fremd markiert, verweigern die Skills Abbau des Arbeitsblocks und Reroll. Handel bleibt erlaubt (VISION: Rücksicht).
- … das experimentelle „Villager Trade Rebalance" aktiv ist → andere Angebotspools. `trade_offers` liest nur, was da ist. Annahmen über Bibliothekar-Bücher stehen in `warnings` (?).

## Risiken und offene Fragen
- Methodennamen `setSelectionHint`, `tryMoveItems`, `ClickType.QUICK_MOVE` und das Dorfbewohner-NBT-Format in 26.3 (?).
- Wartezeit bis zur Arbeitsblock-Übernahme (Brain-Zyklus) ist geschätzt (?).
- Offene Entscheidung: Darf der Bot Arbeitsblöcke in fremden Dörfern abbauen (Reroll in natürlichen Dörfern auf Mehrspieler-Servern)?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
